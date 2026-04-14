# Databricks notebook source
# MAGIC %md
# MAGIC # 0. Setup and Configuration - Product Matching with AI Gateway
# MAGIC 
# MAGIC **Purpose:** Central configuration for product matching pipeline with AI Gateway integration
# MAGIC 
# MAGIC ## What This Notebook Provides:
# MAGIC - AI Gateway endpoint configuration (Claude Haiku, Llama, Sonnet)
# MAGIC - Application-level guardrails (PII, token limits, cost control)
# MAGIC - Enhanced inference logging (24-field schema)
# MAGIC - Unified configuration for all pipeline notebooks
# MAGIC 
# MAGIC ## Workstream 2: Product Matching Use Case
# MAGIC This extends Workstream 1's AI Gateway to the full product matching pipeline:
# MAGIC 1. Data cleaning and embedding
# MAGIC 2. FAISS-based candidate retrieval
# MAGIC 3. Cross-encoder reranking
# MAGIC 4. **LLM matching with AI Gateway + guardrails**
# MAGIC 5. **LLM remarks with AI Gateway + guardrails**

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Import Libraries

# COMMAND ----------

from mlflow.deployments import get_deploy_client
import json
import re
from datetime import datetime
import pandas as pd
from pyspark.sql import functions as F
from pyspark.sql.types import StructType, StructField, StringType, IntegerType, LongType, FloatType, BooleanType
import time
import random
import string

print("Libraries imported successfully")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. AI Gateway Configuration

# COMMAND ----------

# Initialize MLflow Deployments client
client = get_deploy_client("databricks")

# Foundation Model endpoints configuration
# Aligned with Workstream 1 AI Gateway setup
ENDPOINTS_CONFIG = {
    "claude_haiku": {
        "name": "databricks-claude-haiku-4-5",
        "display": "Claude Haiku 4.5",
        "cost_per_1m_in": 0.25,
        "cost_per_1m_out": 1.25,
        "recommended_for": "PRIMARY - Speed + Thai language + Cost balance",
        "color": "🟢",
        "temperature": 0.1,  # Low temperature for consistent matching
        "max_tokens": 300
    },
    "llama_70b": {
        "name": "databricks-meta-llama-3-3-70b-instruct",
        "display": "Llama 3.3 70B",
        "cost_per_1m_in": 0.001,
        "cost_per_1m_out": 0.001,
        "recommended_for": "BACKUP - Ultra-low cost alternative",
        "color": "🟡",
        "temperature": 0.1,
        "max_tokens": 300
    },
    "claude_sonnet": {
        "name": "databricks-claude-sonnet-4-5",
        "display": "Claude Sonnet 4.5",
        "cost_per_1m_in": 3.00,
        "cost_per_1m_out": 15.00,
        "recommended_for": "REFERENCE - Highest accuracy for validation",
        "color": "🟠",
        "temperature": 0.1,
        "max_tokens": 300
    }
}

# Default endpoint for product matching
DEFAULT_ENDPOINT = "claude_haiku"

print("AI Gateway Configuration:")
print("=" * 70)
for key, config in ENDPOINTS_CONFIG.items():
    print(f"{config['color']} {config['display']:22s} → {config['recommended_for']}")
print("=" * 70)
print(f"Default endpoint: {ENDPOINTS_CONFIG[DEFAULT_ENDPOINT]['display']}")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Database and Table Configuration

# COMMAND ----------

# Database configuration
DATABASE = "dev.t4_aa_items_mapping"

# Input tables
TABLES = {
    "source_items": f"{DATABASE}.dbk_sample_candidates",  # Candidate pairs (Makro source items)
    "competitor_items": f"{DATABASE}.item_master_lotuss",  # Competitor items (Lotuss)
    "embeddings": f"{DATABASE}.stg_item_map_embeddings",  # Pre-computed embeddings
}

# Output tables
OUTPUT_TABLES = {
    "candidates": f"{DATABASE}.product_matching_candidates",  # Retrieved candidates
    "llm_matches": f"{DATABASE}.product_matching_llm_results",  # LLM matching results
    "llm_remarks": f"{DATABASE}.product_matching_llm_remarks",  # LLM annotations
    "inference_log": f"{DATABASE}.product_matching_inference_log",  # Unified inference logging
}

print("Database Configuration:")
print("=" * 70)
print(f"Database: {DATABASE}")
print()
print("Input Tables:")
for name, table in TABLES.items():
    print(f"  {name:20s}: {table}")
print()
print("Output Tables:")
for name, table in OUTPUT_TABLES.items():
    print(f"  {name:20s}: {table}")
print("=" * 70)
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Application-Level Guardrails
# MAGIC 
# MAGIC **Cost Control & Security for LLM Calls**
# MAGIC 
# MAGIC Inherited from Workstream 1 AI Gateway:
# MAGIC - PII detection (email, phone, Thai phone, SSN, credit cards, Thai ID)
# MAGIC - Location PII (house numbers, postal codes, precise coordinates)
# MAGIC - Input length limits (4K chars ≈ 1K tokens)
# MAGIC - Output token limits (300 tokens max)
# MAGIC - Candidate count limits (50 max per request)

# COMMAND ----------

# Guardrails configuration
MAX_INPUT_CHARS = 4000   # ~1K tokens (product matching optimized)
MAX_OUTPUT_TOKENS = 300  # JSON response should be small
MAX_CANDIDATES = 50      # Limit number of candidates per request

def validate_guardrails(messages, candidates=None, max_tokens=None):
    """
    Application-level guardrails validation - COST CONTROL for product matching
    Returns: (is_valid: bool, error_message: str or None)
    """
    
    # 1. PII Detection - check for sensitive data
    pii_patterns = {
        'email': r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
        'phone': r'\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b',  # US/International format
        'thai_phone': r'\b0[0-9]-\d{4}-\d{4}\b',  # Thai phone: 0X-XXXX-XXXX format (requires dashes, exactly 10 digits)
        'ssn': r'\b\d{3}-\d{2}-\d{4}\b',
        'credit_card': r'\b\d{4}[\s-]\d{4}[\s-]\d{4}[\s-]\d{4}\b',
        'thai_id': r'\b\d-\d{4}-\d{5}-\d{2}-\d\b',  # Thai National ID
        # Address patterns
        'house_number_th': r'(?:บ้านเลขที่|เลขที่)\s*\d+(?:/\d+)?',
        'house_number_en': r'(?i)(?:house\s*no\.?|no\.?)\s*\d+(?:/\d+)?',
        'postal_code_th': r'\b\d{5}\b',
        'precise_coordinates': r'\b\d{1,3}\.\d{6,}\s*,\s*\d{1,3}\.\d{6,}\b'
    }
    
    # Convert messages to text for scanning
    full_text = json.dumps(messages)
    
    for pii_type, pattern in pii_patterns.items():
        if re.search(pattern, full_text):
            return False, f"PII detected: {pii_type}. Remove sensitive data before sending."
    
    # 2. Input Length Validation
    total_chars = len(full_text)
    estimated_tokens = total_chars // 4
    
    if total_chars > MAX_INPUT_CHARS:
        return False, f"Prompt too long: {total_chars:,} chars (~{estimated_tokens:,} tokens). Max: {MAX_INPUT_CHARS:,} chars."
    
    # 3. Output Length Validation
    if max_tokens and max_tokens > MAX_OUTPUT_TOKENS:
        return False, f"max_tokens too high: {max_tokens}. Max: {MAX_OUTPUT_TOKENS}."
    
    # 4. Candidates Limit
    if candidates and len(candidates) > MAX_CANDIDATES:
        return False, f"Too many candidates: {len(candidates)}. Max: {MAX_CANDIDATES}."
    
    # 5. Empty Input Check
    if not messages or len(messages) == 0:
        return False, "Empty prompt. Provide at least one message."
    
    # 6. Malformed JSON Check
    try:
        json.dumps(messages)
    except Exception as e:
        return False, f"Invalid message format: {str(e)}"
    
    return True, None

print("Application-level guardrails loaded")
print(f"  Max input length: {MAX_INPUT_CHARS:,} chars (~{MAX_INPUT_CHARS//4:,} tokens)")
print(f"  Max output tokens: {MAX_OUTPUT_TOKENS}")
print(f"  Max candidates: {MAX_CANDIDATES}")
print(f"  PII detection: 11 patterns (email, phone, Thai ID, addresses, coordinates, etc.)")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Enhanced Inference Logging
# MAGIC 
# MAGIC **24-Field Schema from Workstream 1**
# MAGIC 
# MAGIC Logs all LLM interactions to unified table for monitoring, cost tracking, and quality analysis.

# COMMAND ----------

def log_inference_request(endpoint_name, request_data, response_data, start_time, end_time, 
                         status_code=200, error_msg=None, source_item_id=None, source_item_name=None,
                         matched_product_id=None, match_confidence=None, candidate_count=None,
                         model_name=None, guardrail_triggered=None, spark_session=None):
    """
    Log inference request with enhanced KPIs to unified table
    
    24-field schema:
    - Core: request_id, timestamp, date, endpoint_name, model_name
    - Business: source_item_id, source_item_name, candidate_count
    - Match: matched_product_id, match_confidence, match_status, json_parse_success
    - Performance: status_code, execution_time_ms
    - Tokens: input_tokens, output_tokens, total_tokens
    - Config: temperature, max_tokens_requested
    - Cost: estimated_cost_usd
    - Guardrails: guardrail_triggered
    - Raw: request, response, error
    """
    try:
        # Use provided spark session or get from globals
        _spark = spark_session if spark_session else spark
        # Generate unique request ID
        timestamp_ms = int(start_time * 1000)
        random_suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
        request_id = f"req_{timestamp_ms}_{random_suffix}"
        
        # Calculate execution time
        execution_time_ms = int((end_time - start_time) * 1000)
        
        # Extract token usage and calculate cost
        input_tokens = 0
        output_tokens = 0
        total_tokens = 0
        estimated_cost = 0.0
        
        if response_data and 'usage' in response_data:
            usage = response_data['usage']
            input_tokens = usage.get('prompt_tokens', 0)
            output_tokens = usage.get('completion_tokens', 0)
            total_tokens = usage.get('total_tokens', 0)
            
            # Calculate cost based on endpoint
            endpoint_key = None
            for key, config in ENDPOINTS_CONFIG.items():
                if config['name'] == endpoint_name:
                    endpoint_key = key
                    break
            
            if endpoint_key:
                config = ENDPOINTS_CONFIG[endpoint_key]
                cost_in = (input_tokens / 1_000_000) * config['cost_per_1m_in']
                cost_out = (output_tokens / 1_000_000) * config['cost_per_1m_out']
                estimated_cost = cost_in + cost_out
        
        # Extract temperature and max_tokens from request
        temperature = None
        max_tokens_requested = None
        if request_data and isinstance(request_data, dict):
            temperature = request_data.get('temperature')
            max_tokens_requested = request_data.get('max_tokens')
        
        # Determine match status
        match_status = "success" if status_code == 200 and matched_product_id else "no_match"
        if status_code != 200:
            match_status = "error"
        if guardrail_triggered:
            match_status = "blocked"
        
        # JSON parse success indicator
        json_parse_success = True if matched_product_id is not None else False
        
        # Build log row
        log_data = {
            "databricks_request_id": request_id,
            "timestamp_ms": timestamp_ms,
            "date": datetime.fromtimestamp(start_time).strftime('%Y-%m-%d'),
            "endpoint_name": endpoint_name,
            "model_name": model_name or endpoint_name,
            
            "source_item_id": source_item_id,
            "source_item_name": source_item_name,
            "candidate_count": candidate_count,
            
            "matched_product_id": matched_product_id,
            "match_confidence": float(match_confidence) if match_confidence else None,
            "match_status": match_status,
            "json_parse_success": json_parse_success,
            
            "status_code": status_code,
            "execution_time_ms": execution_time_ms,
            
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total_tokens,
            
            "temperature": temperature,
            "max_tokens_requested": max_tokens_requested,
            
            "estimated_cost_usd": estimated_cost,
            
            "guardrail_triggered": guardrail_triggered,
            
            "request": json.dumps(request_data) if request_data else None,
            "response": json.dumps(response_data) if response_data else None,
            "error": error_msg
        }
        
        # Convert to Spark DataFrame with explicit schema to handle None values
        from pyspark.sql.types import StructType, StructField, StringType, IntegerType, LongType, FloatType, BooleanType
        
        schema = StructType([
            StructField("databricks_request_id", StringType(), True),
            StructField("timestamp_ms", LongType(), True),
            StructField("date", StringType(), True),
            StructField("endpoint_name", StringType(), True),
            StructField("model_name", StringType(), True),
            StructField("source_item_id", StringType(), True),
            StructField("source_item_name", StringType(), True),
            StructField("candidate_count", IntegerType(), True),
            StructField("matched_product_id", StringType(), True),
            StructField("match_confidence", FloatType(), True),
            StructField("match_status", StringType(), True),
            StructField("json_parse_success", BooleanType(), True),
            StructField("status_code", IntegerType(), True),
            StructField("execution_time_ms", IntegerType(), True),
            StructField("input_tokens", IntegerType(), True),
            StructField("output_tokens", IntegerType(), True),
            StructField("total_tokens", IntegerType(), True),
            StructField("temperature", FloatType(), True),
            StructField("max_tokens_requested", IntegerType(), True),
            StructField("estimated_cost_usd", FloatType(), True),
            StructField("guardrail_triggered", StringType(), True),
            StructField("request", StringType(), True),
            StructField("response", StringType(), True),
            StructField("error", StringType(), True)
        ])
        
        log_df = _spark.createDataFrame([log_data], schema=schema)
        log_df.write.mode("append").saveAsTable(OUTPUT_TABLES['inference_log'])
        
        return True
    except Exception as e:
        print(f"WARNING: Failed to log inference request: {str(e)}")
        return False

print("Enhanced inference logging loaded")
print(f"  Target table: {OUTPUT_TABLES['inference_log']}")
print(f"  Schema: 24 fields (core, business, match, performance, tokens, cost, guardrails, raw)")
print()

# COMMAND ----------

# Initialize inference log table if it doesn't exist
inference_log_schema = StructType([
    StructField("databricks_request_id", StringType(), True),
    StructField("timestamp_ms", LongType(), True),
    StructField("date", StringType(), True),
    StructField("endpoint_name", StringType(), True),
    StructField("model_name", StringType(), True),
    StructField("source_item_id", StringType(), True),
    StructField("source_item_name", StringType(), True),
    StructField("candidate_count", IntegerType(), True),
    StructField("matched_product_id", StringType(), True),
    StructField("match_confidence", FloatType(), True),
    StructField("match_status", StringType(), True),
    StructField("json_parse_success", BooleanType(), True),
    StructField("status_code", IntegerType(), True),
    StructField("execution_time_ms", IntegerType(), True),
    StructField("input_tokens", IntegerType(), True),
    StructField("output_tokens", IntegerType(), True),
    StructField("total_tokens", IntegerType(), True),
    StructField("temperature", FloatType(), True),
    StructField("max_tokens_requested", IntegerType(), True),
    StructField("estimated_cost_usd", FloatType(), True),
    StructField("guardrail_triggered", StringType(), True),
    StructField("request", StringType(), True),
    StructField("response", StringType(), True),
    StructField("error", StringType(), True)
])

# Create empty table if it doesn't exist
try:
    spark.table(OUTPUT_TABLES['inference_log'])
    print(f"Inference log table already exists: {OUTPUT_TABLES['inference_log']}")
except:
    empty_df = spark.createDataFrame([], schema=inference_log_schema)
    empty_df.write.mode("overwrite").saveAsTable(OUTPUT_TABLES['inference_log'])
    print(f"Created inference log table: {OUTPUT_TABLES['inference_log']}")

print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. Helper Functions

# COMMAND ----------

def parse_json_response(content):
    """
    Robust JSON parser for LLM responses
    Returns: (matched_id, confidence, reason, parse_success)
    """
    if not content or not isinstance(content, str):
        return None, None, "Empty response", False
    
    content = content.strip()
    
    # Remove markdown code blocks
    if content.startswith('```json'):
        content = content[7:]
    elif content.startswith('```'):
        content = content[3:]
    
    if content.endswith('```'):
        content = content[:-3]
    
    content = content.strip()
    
    # Try to parse JSON
    try:
        parsed = json.loads(content)
        matched_id = parsed.get("matched_id")
        confidence = parsed.get("confidence")
        reason = parsed.get("reason", "No reason provided")
        return matched_id, confidence, reason, True
    except json.JSONDecodeError:
        # Try to extract from partial JSON
        try:
            # Look for matched_id pattern
            id_match = re.search(r'"matched_id":\s*"([^"]+)"', content)
            conf_match = re.search(r'"confidence":\s*([\d.]+)', content)
            
            matched_id = id_match.group(1) if id_match else None
            confidence = float(conf_match.group(1)) if conf_match else None
            
            if matched_id or confidence:
                return matched_id, confidence, "Partial parse", False
        except:
            pass
        
        return None, None, f"Parse error: {content[:100]}", False

print("Helper functions loaded")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 7. Configuration Summary

# COMMAND ----------

print("=" * 80)
print(" PRODUCT MATCHING PIPELINE - AI GATEWAY CONFIGURATION")
print("=" * 80)
print()
print("Workstream: #2 - Product Matching Use Case")
print("Integration: AI Gateway from Workstream 1")
print()
print("ENDPOINTS:")
for key, config in ENDPOINTS_CONFIG.items():
    print(f"   {config['color']} {config['display']:22s} - {config['recommended_for']}")
print()
print("TABLES:")
print(f"   Inference Log: {OUTPUT_TABLES['inference_log']}")
print(f"   Candidates:    {OUTPUT_TABLES['candidates']}")
print(f"   LLM Matches:   {OUTPUT_TABLES['llm_matches']}")
print()
print("GUARDRAILS:")
print(f"   PII Detection: 11 patterns")
print(f"   Input Limit:   {MAX_INPUT_CHARS:,} chars")
print(f"   Output Limit:  {MAX_OUTPUT_TOKENS} tokens")
print(f"   Candidate Max: {MAX_CANDIDATES} items")
print()
print("=" * 80)
print("Configuration complete - Ready for product matching pipeline")
print("=" * 80)
