# Databricks notebook source
# MAGIC %md
# MAGIC # 3. Compare All 4 Endpoints - Thai Product Matching with Cost Control
# MAGIC
# MAGIC **Purpose:** Compare 4 Foundation Model APIs for Thai language product matching
# MAGIC
# MAGIC ## Endpoints Being Tested:
# MAGIC 1. **Claude Haiku 4.5** - Fast + Thai language support (PRIMARY)
# MAGIC 2. **GPT OSS 120B** - Open-source alternative (Cost-free)
# MAGIC 3. **Claude Sonnet 4.5** - Highest accuracy baseline
# MAGIC 4. **Llama 3.3 70B** - Meta's open model (Mid-tier)
# MAGIC
# MAGIC ## What This Tests:
# MAGIC - Thai language product matching accuracy across 4 models
# MAGIC - Response quality and JSON parsing success rate
# MAGIC - Performance comparison (latency, tokens, cost)
# MAGIC - Cost-controlled guardrails validation
# MAGIC - Side-by-side model comparison
# MAGIC
# MAGIC ## Cost Control Features:
# MAGIC - Input limited to 4K chars (~1K tokens)
# MAGIC - Output limited to 300 tokens
# MAGIC - Max 50 candidates per request
# MAGIC - PII detection and validation
# MAGIC - Manual inference table logging for all models
# MAGIC - Unified logging table for easy comparison

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Setup

# COMMAND ----------

from mlflow.deployments import get_deploy_client
import json
from datetime import datetime
import pandas as pd
from pyspark.sql import functions as F
from pyspark.sql.types import StructType, StructField, StringType, IntegerType, LongType
import random
import string
import time
import re

# Initialize client
client = get_deploy_client("databricks")

# Multi-endpoint configuration for Thai product matching
endpoints_config = {
    "claude_haiku": {
        "name": "databricks-claude-haiku-4-5",
        "display": "Claude Haiku 4.5",
        "cost_per_1m_in": 0.25,
        "cost_per_1m_out": 1.25,
        "recommended_for": "Speed + Thai language (PRIMARY)",
        "color": "🟢"
    },
    "gpt_oss": {
        "name": "databricks-gpt-oss-120b",
        "display": "GPT OSS 120B",
        "cost_per_1m_in": 0.0,
        "cost_per_1m_out": 0.0,
        "recommended_for": "Cost-free open source",
        "color": "🔵"
    },
    "claude_sonnet": {
        "name": "databricks-claude-sonnet-4-5",
        "display": "Claude Sonnet 4.5",
        "cost_per_1m_in": 3.00,
        "cost_per_1m_out": 15.00,
        "recommended_for": "Highest accuracy",
        "color": "🟠"
    },
    "llama_70b": {
        "name": "databricks-meta-llama-3-3-70b-instruct",
        "display": "Llama 3.3 70B",
        "cost_per_1m_in": 0.001,
        "cost_per_1m_out": 0.001,
        "recommended_for": "Meta open model - mid-tier",
        "color": "🟡"
    }
}

# Unified inference logging table (all models log to same table)
INFERENCE_TABLE = "dev.t4_aa_items_mapping.inference_table_payload"

print("Setup complete - Testing 4 Endpoints")
print("=" * 70)
for key, config in endpoints_config.items():
    print(f"{config['display']:22s} → {config['recommended_for']}")
print("=" * 70)
print(f"Unified logging table: {INFERENCE_TABLE}")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1.5 Manual Inference Logging Helper

# COMMAND ----------

def log_inference_request(endpoint_name, request_data, response_data, start_time, end_time, 
                         status_code=200, error_msg=None, source_item_id=None, source_item_name=None,
                         matched_product_id=None, match_confidence=None, candidate_count=None,
                         model_name=None, guardrail_triggered=None):
    """Log inference request with enhanced KPIs to unified table - ALL MODELS"""
    try:
        # Generate unique request ID using timestamp + random suffix
        timestamp_ms = int(start_time.timestamp() * 1000)
        random_suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
        request_id = f"req_{timestamp_ms}_{random_suffix}"
        execution_time_ms = int((end_time - start_time).total_seconds() * 1000)
        
        # Extract token usage
        usage = response_data.get('usage', {}) if response_data else {}
        input_tokens = usage.get('prompt_tokens', 0)
        output_tokens = usage.get('completion_tokens', 0)
        total_tokens = usage.get('total_tokens', 0)
        
        # Extract model configuration from request
        temperature = request_data.get('temperature', 0.0) if request_data else 0.0
        max_tokens_requested = request_data.get('max_tokens', 0) if request_data else 0
        
        # Calculate cost based on endpoint pricing
        cost_per_1m_in = 0.0
        cost_per_1m_out = 0.0
        if 'claude-haiku' in endpoint_name:
            cost_per_1m_in, cost_per_1m_out = 0.25, 1.25
        elif 'gpt-oss' in endpoint_name:
            cost_per_1m_in, cost_per_1m_out = 0.0, 0.0
        elif 'claude-sonnet' in endpoint_name:
            cost_per_1m_in, cost_per_1m_out = 3.00, 15.00
        else:
            cost_per_1m_in, cost_per_1m_out = 0.001, 0.001  # Llama default
        
        estimated_cost_usd = (input_tokens * cost_per_1m_in / 1_000_000) + (output_tokens * cost_per_1m_out / 1_000_000)
        
        # Determine match status and parse JSON response
        match_status = "error"
        json_parse_success = False
        if response_data and status_code == 200:
            try:
                content = response_data.get('choices', [{}])[0].get('message', {}).get('content', '')
                parsed = json.loads(content)
                json_parse_success = True
                if parsed.get('matched_id'):
                    match_status = "matched"
                else:
                    match_status = "no_match"
            except:
                match_status = "parse_error"
        elif error_msg:
            match_status = "error"
        elif guardrail_triggered:
            match_status = "blocked_by_guardrail"
        
        # Define ENHANCED schema with business KPIs
        from pyspark.sql.types import FloatType, BooleanType
        schema = StructType([
            # Core identifiers
            StructField("databricks_request_id", StringType(), False),
            StructField("timestamp_ms", LongType(), False),
            StructField("date", StringType(), False),
            StructField("endpoint_name", StringType(), False),
            StructField("model_name", StringType(), True),
            
            # Business context
            StructField("source_item_id", StringType(), True),
            StructField("source_item_name", StringType(), True),
            StructField("candidate_count", IntegerType(), True),
            
            # Match results (CRITICAL KPIs)
            StructField("matched_product_id", StringType(), True),
            StructField("match_confidence", FloatType(), True),
            StructField("match_status", StringType(), True),
            StructField("json_parse_success", BooleanType(), False),
            
            # Performance metrics
            StructField("status_code", IntegerType(), False),
            StructField("execution_time_ms", LongType(), False),
            
            # Token usage
            StructField("input_tokens", IntegerType(), False),
            StructField("output_tokens", IntegerType(), False),
            StructField("total_tokens", IntegerType(), False),
            
            # Model configuration
            StructField("temperature", FloatType(), True),
            StructField("max_tokens_requested", IntegerType(), True),
            
            # Cost tracking (CRITICAL)
            StructField("estimated_cost_usd", FloatType(), True),
            
            # Guardrails
            StructField("guardrail_triggered", StringType(), True),
            
            # Raw data (for debugging)
            StructField("request", StringType(), True),
            StructField("response", StringType(), True),
            StructField("error", StringType(), True)
        ])
        
        # Create log entry with enhanced fields
        log_data = [(
            request_id,
            timestamp_ms,
            start_time.date().isoformat(),
            endpoint_name,
            model_name,
            source_item_id,
            source_item_name,
            candidate_count,
            matched_product_id,
            float(match_confidence) if match_confidence else None,
            match_status,
            json_parse_success,
            status_code,
            execution_time_ms,
            input_tokens,
            output_tokens,
            total_tokens,
            float(temperature),
            max_tokens_requested,
            float(estimated_cost_usd),
            guardrail_triggered,
            json.dumps(request_data),
            json.dumps(response_data) if response_data else None,
            error_msg
        )]
        
        # Create DataFrame with explicit schema and append to table
        log_df = spark.createDataFrame(log_data, schema=schema)
        log_df.write.format("delta").mode("append").option("mergeSchema", "true").saveAsTable(INFERENCE_TABLE)
        
        return request_id
    except Exception as e:
        print(f"WARNING: Failed to log inference request: {e}")
        return None

print("Manual logging helper loaded")
print(f"  All models will log to: {INFERENCE_TABLE}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1.6 Application-Level Guardrails (Cost Control)

# COMMAND ----------

# Guardrails configuration - PRODUCT MATCHING OPTIMIZED
MAX_INPUT_CHARS = 4000   # ~1K tokens (product matching needs ~400-600 tokens max)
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
        'thai_phone': r'\b0[0-9]{1,2}[-.\s]?\d{3}[-.\s]?\d{4}\b',  # Thai phone format (10 digits starting with 0)
        'ssn': r'\b\d{3}-\d{2}-\d{4}\b',
        'credit_card': r'\b\d{4}[\s-]\d{4}[\s-]\d{4}[\s-]\d{4}\b',  # Full 16-digit format
        'thai_id': r'\b\d-\d{4}-\d{5}-\d{2}-\d\b',  # Thai National ID format (13 digits)
        # Address patterns (high-precision indicators)
        'house_number_th': r'(?:บ้านเลขที่|เลขที่)\s*\d+(?:/\d+)?',  # Thai house numbers
        'house_number_en': r'(?i)(?:house\s*no\.?|no\.?)\s*\d+(?:/\d+)?',  # English house numbers
        'postal_code_th': r'\b\d{5}\b',  # 5-digit Thai postal code
        # High-precision coordinates (> 5 decimal places indicates exact location)
        'precise_coordinates': r'\b\d{1,3}\.\d{6,}\s*,\s*\d{1,3}\.\d{6,}\b'  # Lat/long with >5 decimals
    }
    
    # Convert messages to text for scanning
    full_text = json.dumps(messages)
    
    for pii_type, pattern in pii_patterns.items():
        if re.search(pattern, full_text):
            return False, f"PII detected: {pii_type}. Remove sensitive data before sending."
    
    # 2. Input Length Validation - COST CONTROL for product matching
    total_chars = len(full_text)
    estimated_tokens = total_chars // 4
    
    if total_chars > MAX_INPUT_CHARS:
        return False, f"Prompt too long: {total_chars:,} chars (~{estimated_tokens:,} tokens). Max: {MAX_INPUT_CHARS:,} chars (~{MAX_INPUT_CHARS//4:,} tokens). For product matching, keep prompts concise."
    
    # 2.5. Output Length Validation - COST CONTROL
    if max_tokens and max_tokens > MAX_OUTPUT_TOKENS:
        return False, f"max_tokens too high: {max_tokens}. Max: {MAX_OUTPUT_TOKENS}. Product matching JSON responses should be small."
    
    # 3. Candidates Limit - prevent excessive data
    if candidates and len(candidates) > MAX_CANDIDATES:
        return False, f"Too many candidates: {len(candidates)}. Max: {MAX_CANDIDATES}. Use retrieval/reranking to reduce."
    
    # 4. Empty Input Check
    if not messages or len(messages) == 0:
        return False, "Empty prompt. Provide at least one message."
    
    # 5. Malformed JSON Check
    try:
        json.dumps(messages)
    except Exception as e:
        return False, f"Invalid message format: {str(e)}"
    
    return True, None

print("Application-level guardrails loaded - COST CONTROL FOR ALL MODELS")
print(f"  Max input length: {MAX_INPUT_CHARS:,} chars (~{MAX_INPUT_CHARS//4:,} tokens)")
print(f"  Max output tokens: {MAX_OUTPUT_TOKENS}")
print(f"  Max candidates: {MAX_CANDIDATES}")
print(f"  PII detection: Enabled (email, phone, Thai phone, SSN, credit card, Thai ID, house numbers, postal codes, precise coordinates)")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1.7 Location De-PII Helper (Optional - for address/coordinate data)
# MAGIC
# MAGIC **When to use:** If you have DataFrames with address fields (Destination) and lat/long coordinates that need de-identification before sending to LLM endpoints.
# MAGIC
# MAGIC **What it does:**
# MAGIC - Removes house numbers (Thai: เลขที่/บ้านเลขที่, English: No/No./House No)
# MAGIC - Strips numeric prefixes and postal codes
# MAGIC - Reduces lat/long precision to 5 decimal places (~1.1m accuracy)
# MAGIC - Normalizes spacing and formatting
# MAGIC
# MAGIC **Note:** This function is for DataFrame preprocessing. The PII guardrails above already detect address patterns in text prompts.

# COMMAND ----------

def de_pii_locations(df):
    \"\"\"
    De-identify location information in DataFrames with address and coordinate columns.
    
    Args:
        df: DataFrame with 'Destination', 'DestinationLatitude', 'DestinationLongitude' columns
        
    Returns:
        DataFrame with sanitized 'destination_sanitized' column and rounded coordinates
        
    Usage:
        df_clean = de_pii_locations(df)
        # Then use df_clean['destination_sanitized'] instead of raw 'Destination' in prompts
    \"\"\"
    
    # Regex patterns for address de-PII
    pattern_th_house = r'(?:บ้านเลขที่|เลขที่)(?:[ ,]*\\S*\\d\\S*)+'  # Thai house numbers
    pattern_en_house = r'(?i)(?:house\\s*no\\.?|no\\.?)(?:\\s*\\S*\\d\\S*)+'  # English house numbers
    pattern_big_number = r'^\\d+,\\d{3}(?:/\\d+)?[ ,]*'  # Big numeric prefix like '1,500/30'
    pattern_first_block = r'^(?:(?=[^ ,]*\\d[^ ,]*\\d)[^ ,]+|\\d(?=[ ,]|$))[ ,]*'  # Generic numeric first block
    pattern_th_postcode = r'[ ,]*\\d{5}\\s*$'  # 5-digit trailing postal code
    
    # Clean destination text
    clean_dest = F.col(\"Destination\")
    clean_dest = F.regexp_replace(clean_dest, pattern_th_house, \"\")  # Remove Thai house numbers
    clean_dest = F.regexp_replace(clean_dest, pattern_en_house, \"\")  # Remove English house numbers
    clean_dest = F.regexp_replace(clean_dest, pattern_big_number, \"\")  # Remove big numeric prefixes
    clean_dest = F.regexp_replace(clean_dest, pattern_first_block, \"\")  # Remove generic first block
    clean_dest = F.regexp_replace(clean_dest, pattern_th_postcode, \"\")  # Remove postal codes
    clean_dest = F.regexp_replace(clean_dest, \",\", \" \")  # Replace commas with spaces
    clean_dest = F.regexp_replace(clean_dest, r\"\\s+\", \" \")  # Collapse multiple spaces
    clean_dest = F.trim(clean_dest)  # Trim edges
    
    df_clean = df.withColumn(\"destination_sanitized\", clean_dest)
    
    # De-PII lat/long → 5 decimal places (~1.1 meter precision, sufficient for area-level location)
    df_clean = (
        df_clean
        .withColumn(
            \"DestinationLatitude\",
            F.round(F.col(\"DestinationLatitude\"), 5).cast(\"decimal(38,5)\")
        )
        .withColumn(
            \"DestinationLongitude\",
            F.round(F.col(\"DestinationLongitude\"), 5).cast(\"decimal(38,5)\")
        )
    )
    
    return df_clean

print(\"Location de-PII helper loaded (optional - use when processing address/coordinate data)\")
print(\"  • Sanitizes Thai/English house numbers and postal codes\")
print(\"  • Rounds coordinates to 5 decimals (~1.1m precision)\")
print(\"  • Use: df_clean = de_pii_locations(df)\")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Load Sample Data (Thai Products)

# COMMAND ----------

# Load candidate data
df_candidates = spark.table("dev.t4_aa_items_mapping.dbk_sample_candidates")

# Select 5 different items for comprehensive Thai language testing
df_sample_items = df_candidates.select("item_id", "product_name").distinct().limit(5)

print("Test Dataset - Thai Product Matching:")
print(f"Items to test: {df_sample_items.count()}")
print()

# Display sample items
df_sample_items.show(truncate=False)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Build Test Cases

# COMMAND ----------

# Create test cases from sample items
test_cases = []

for item_row in df_sample_items.collect():
    item_id = item_row["item_id"]
    item_name = item_row["product_name"]
    
    # Get candidates for this item
    df_item_candidates = df_candidates.filter(F.col("item_id") == item_id).limit(5)
    candidates_list = []
    
    for cand_row in df_item_candidates.collect():
        # Convert Row to dict for easier access with defaults
        cand_dict = cand_row.asDict()
        candidates_list.append({
            "id": cand_dict["competitor_item_id"],
            "name": cand_dict["competitor_product_name"],
            "brand": cand_dict.get("candidate_brand", "Unknown"),
            "score": float(cand_dict.get("rerank_score", 0.0))
        })
    
    test_cases.append({
        "item_id": item_id,
        "item_name": item_name,
        "candidates": candidates_list
    })

print(f"SUCCESS: Created {len(test_cases)} test cases with Thai product names")
print(f"         Each test case has {len(test_cases[0]['candidates'])} candidates")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3.5 Robust JSON Response Parser

# COMMAND ----------

def parse_json_response(content):
    """
    Robust JSON parser that handles common formatting issues in LLM responses
    Returns: (matched_id, confidence, reason, parse_success)
    """
    if not content or not isinstance(content, str):
        return None, None, "Empty response", False
    
    # Strip whitespace
    content = content.strip()
    
    # Remove markdown code blocks if present
    if content.startswith('```json'):
        content = content[7:]  # Remove ```json
    elif content.startswith('```'):
        content = content[3:]  # Remove ```
    
    if content.endswith('```'):
        content = content[:-3]  # Remove trailing ```
    
    content = content.strip()
    
    # Try to parse JSON
    try:
        parsed = json.loads(content)
        matched_id = parsed.get("matched_id")
        confidence = parsed.get("confidence")
        reason = parsed.get("reason", "")
        
        # Validate required fields exist
        if "matched_id" not in parsed or "confidence" not in parsed:
            return None, None, f"Missing required fields in response", False
        
        return matched_id, confidence, reason, True
        
    except json.JSONDecodeError as e:
        # Try to extract JSON from text that might have extra content
        try:
            # Look for JSON object in the content
            start_idx = content.find('{')
            end_idx = content.rfind('}')
            
            if start_idx >= 0 and end_idx >= 0 and end_idx > start_idx:
                json_str = content[start_idx:end_idx+1]
                parsed = json.loads(json_str)
                matched_id = parsed.get("matched_id")
                confidence = parsed.get("confidence")
                reason = parsed.get("reason", "")
                
                if "matched_id" in parsed and "confidence" in parsed:
                    return matched_id, confidence, reason, True
        except:
            pass
        
        # Parsing failed
        return None, None, content[:100], False

print("Robust JSON parser loaded")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Define Product Matching Prompt

# COMMAND ----------

def create_matching_prompt(item_name, candidates):
    """Create standardized product matching prompt for Thai products"""
    
    instruction = """You are a product matching assistant. Given a source product and a list of candidate products, determine which candidate is the best match.

Return ONLY a JSON object with this exact format:
{
    "matched_id": "candidate_id or null if no good match",
    "confidence": 0.95,
    "reason": "brief explanation why this is the best match"
}"""

    user_message = f"""Source Product: {item_name}

Candidates:
{json.dumps(candidates, indent=2, ensure_ascii=False)}

Which candidate is the best match? Return only JSON."""

    return [
        {"role": "system", "content": instruction},
        {"role": "user", "content": user_message}
    ]

# Test prompt creation
test_prompt = create_matching_prompt(
    test_cases[0]["item_name"], 
    test_cases[0]["candidates"]
)

print("Sample Prompt (Thai Product):")
print("=" * 70)
print(test_prompt[1]["content"][:500] + "...")
print("=" * 70)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Run All 3 Endpoints Comparison

# COMMAND ----------

print("Running 3-Endpoint Comparison - Thai Product Matching")
print("=" * 70)

all_results = []

for test_case in test_cases:
    item_id = test_case["item_id"]
    item_name = test_case["item_name"]
    candidates = test_case["candidates"]
    
    print(f"\nTesting: {item_name}")
    print("-" * 70)
    
    # Create prompt for this item
    messages = create_matching_prompt(item_name, candidates)
    
    # Validate guardrails once (same for all models)
    is_valid, error_msg = validate_guardrails(messages, candidates, max_tokens=300)
    
    if not is_valid:
        print(f"BLOCKED: Guardrails validation failed - {error_msg}")
        continue
    
    # Test all 3 endpoints
    for model_key, config in endpoints_config.items():
        endpoint_name = config["name"]
        display_name = config["display"]
        
        print(f"  {display_name:22s}...", end=" ")
        
        try:
            start_time = datetime.now()
            
            # Make prediction
            response = client.predict(
                endpoint=endpoint_name,
                inputs={
                    "messages": messages,
                    "temperature": 0.0,
                    "max_tokens": 300
                }
            )
            
            end_time = datetime.now()
            latency_ms = (end_time - start_time).total_seconds() * 1000
            
            # Extract response
            content = response["choices"][0]["message"]["content"]
            usage = response.get("usage", {})
            
            # Calculate cost
            prompt_tokens = usage.get("prompt_tokens", 0)
            completion_tokens = usage.get("completion_tokens", 0)
            cost = (prompt_tokens * config["cost_per_1m_in"] / 1_000_000) + \
                   (completion_tokens * config["cost_per_1m_out"] / 1_000_000)
            
            # Parse JSON response with robust parser
            matched_id, confidence, reason, parse_success = parse_json_response(content)
            
            # Log successful request with enhanced context
            log_inference_request(
                endpoint_name=endpoint_name,
                request_data={"messages": messages},
                response_data=response,
                start_time=start_time,
                end_time=end_time,
                status_code=200,
                source_item_id=item_id,
                source_item_name=item_name,
                candidate_count=len(candidates),
                model_name=model_key,
                matched_product_id=matched_id,
                match_confidence=confidence
            )
            
            result = {
                "item_id": item_id,
                "item_name": item_name,
                "model": display_name,
                "endpoint": endpoint_name,
                "matched_id": matched_id,
                "confidence": confidence,
                "reason": reason,
                "latency_ms": latency_ms,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
                "cost": cost,
                "success": True,
                "parse_success": parse_success,
                "raw_response": content
            }
            
            print(f"SUCCESS: {latency_ms:.0f}ms, ${cost:.6f}, JSON:{parse_success}")
            if parse_success:
                print(f"      → Matched: {matched_id} (conf: {confidence})")
            
        except Exception as e:
            result = {
                "item_id": item_id,
                "item_name": item_name,
                "model": display_name,
                "endpoint": endpoint_name,
                "error": str(e),
                "success": False
            }
            print(f"ERROR: {str(e)[:50]}")
            
            # Log failed request with enhanced context
            end_time = datetime.now()
            log_inference_request(
                endpoint_name=endpoint_name,
                request_data={"messages": messages},
                response_data=None,
                start_time=start_time,
                end_time=end_time,
                status_code=500,
                source_item_id=item_id,
                source_item_name=item_name,
                candidate_count=len(candidates),
                model_name=model_key,
                error_msg=str(e)
            )
        
        all_results.append(result)
        
        # Small delay between models
        time.sleep(0.5)
    
    # Delay between items
    time.sleep(1)

print("\n" + "=" * 70)
print("Testing complete - All 3 endpoints tested")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. Results Analysis

# COMMAND ----------

# Convert to DataFrame
if not all_results:
    print("ERROR: No results collected. Check if endpoints executed successfully.")
else:
    df_results = pd.DataFrame(all_results)
    
    # Debug: Show columns
    print(f"DEBUG: DataFrame columns: {list(df_results.columns)}")
    print(f"DEBUG: DataFrame shape: {df_results.shape}")
    
    # Check if success column exists
    if 'success' not in df_results.columns:
        print("WARNING: 'success' column missing from results. Showing sample:")
        print(df_results.head())
        df_success = df_results  # Use all results
    else:
        # Filter successful results
        df_success = df_results[df_results['success'] == True].copy()
    
    print("\nRESULTS SUMMARY - 3 ENDPOINT COMPARISON")
    print("=" * 70)
    print(f"Total requests:      {len(df_results)}")
    if 'success' in df_results.columns:
        print(f"Successful:          {len(df_success)}")
        print(f"Failed:              {len(df_results) - len(df_success)}")
    print()
    
    if len(df_success) > 0 and 'model' in df_success.columns:
        # Performance summary by model
        print("PERFORMANCE BY MODEL")
        print("-" * 70)
        
        for model in df_success['model'].unique():
            model_data = df_success[df_success['model'] == model]
            
            # Check if required columns exist
            if all(col in model_data.columns for col in ['latency_ms', 'total_tokens', 'cost']):
                avg_latency = model_data['latency_ms'].mean()
                avg_tokens = model_data['total_tokens'].mean()
                total_cost = model_data['cost'].sum()
                parsed = model_data['parse_success'].sum() if 'parse_success' in model_data.columns else 0
                total = len(model_data)
                
                print(f"{model:22s} Latency: {avg_latency:5.0f}ms  Tokens: {avg_tokens:4.0f}  Cost: ${total_cost:.4f}  JSON: {parsed}/{total}")
            else:
                print(f"{model:22s} - Missing required columns")
        
        print()
        
        # Cost summary
        if 'cost' in df_success.columns:
            print("COST SUMMARY")
            print("-" * 70)
            
            total_cost = df_success['cost'].sum()
            by_model_cost = df_success.groupby('model')['cost'].sum()
            
            print(f"Total cost (all models):  ${total_cost:.4f}")
            for model, cost in by_model_cost.items():
                print(f"  {model:22s} ${cost:.4f}")
            
            print()
        
        # Accuracy summary
        if 'parse_success' in df_success.columns:
            print("MATCHING ACCURACY (JSON Parsing)")
            print("-" * 70)
            
            for model in df_success['model'].unique():
                model_data = df_success[df_success['model'] == model]
                parsed = model_data['parse_success'].sum()
                total = len(model_data)
                
                print(f"{model:22s} Valid JSON: {parsed}/{total} ({parsed/total*100:.0f}%)")
    else:
        print("No successful results to analyze")

print("=" * 70)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 7. Side-by-Side Comparison

# COMMAND ----------

print("DETAILED SIDE-BY-SIDE COMPARISON")
print("=" * 70)

for item_id in df_success['item_id'].unique():
    item_name = df_success[df_success['item_id'] == item_id]['item_name'].iloc[0]
    
    print(f"\nItem: {item_name}")
    print("-" * 70)
    
    item_results = df_success[df_success['item_id'] == item_id]
    
    for _, row in item_results.iterrows():
        print(f"{row['model']:22s} → Matched: {row['matched_id']}")
        print(f"                        Confidence: {row['confidence']}")
        print(f"                        Latency: {row['latency_ms']:.0f}ms  Cost: ${row['cost']:.6f}")
        print(f"                        Reason: {row['reason'][:60]}")
        print()

print("=" * 70)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 8. Detailed Results Table

# COMMAND ----------

# Show full results in a table
display_columns = [
    'item_name', 'model', 'matched_id', 'confidence', 
    'latency_ms', 'total_tokens', 'cost', 'parse_success'
]

df_display = df_success[display_columns].copy()
df_display['latency_ms'] = df_display['latency_ms'].round(0)
df_display['cost'] = df_display['cost'].round(6)

print("DETAILED RESULTS TABLE")
display(df_display)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 9. Check Unified Inference Table

# COMMAND ----------

print("CHECKING UNIFIED INFERENCE TABLE")
print("=" * 70)
print(f"Table: {INFERENCE_TABLE}")
print()

try:
    # Query by endpoint to see all 3 models
    df_by_endpoint = spark.sql(f"""
        SELECT 
            endpoint_name,
            COUNT(*) as request_count,
            AVG(execution_time_ms) as avg_latency_ms,
            SUM(total_tokens) as total_tokens_used,
            SUM(CASE WHEN status_code = 200 THEN 1 ELSE 0 END) as successful,
            SUM(CASE WHEN status_code != 200 THEN 1 ELSE 0 END) as failed
        FROM {INFERENCE_TABLE}
        WHERE date = CURRENT_DATE()
        GROUP BY endpoint_name
        ORDER BY endpoint_name
    """)
    
    print("SUCCESS: Logged requests by endpoint")
    display(df_by_endpoint)
    
    # Show latest 10 requests
    print("\nLatest 10 requests (all models):")
    df_latest = spark.sql(f"""
        SELECT 
            databricks_request_id,
            timestamp_ms,
            endpoint_name,
            status_code,
            execution_time_ms,
            input_tokens,
            output_tokens,
            total_tokens
        FROM {INFERENCE_TABLE}
        WHERE date = CURRENT_DATE()
        ORDER BY timestamp_ms DESC
        LIMIT 10
    """)
    display(df_latest)
    
except Exception as e:
    error_msg = str(e)
    if "not found" in error_msg.lower():
        print(f"WARNING: Table not found yet")
        print("Run the tests above to create the table automatically")
    else:
        print(f"ERROR: {error_msg}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 10. Model Recommendation

# COMMAND ----------

print("MODEL RECOMMENDATION FOR THAI PRODUCT MATCHING")
print("=" * 70)

if len(df_success) > 0:
    # Calculate metrics by model
    metrics = df_success.groupby('model').agg({
        'latency_ms': 'mean',
        'cost': 'sum',
        'parse_success': 'sum',
        'total_tokens': 'mean'
    }).reset_index()
    
    metrics['parse_rate'] = metrics['parse_success'] / df_success.groupby('model').size() * 100
    
    print("\nModel Performance Summary:")
    print("-" * 70)
    for _, row in metrics.iterrows():
        print(f"{row['model']:22s}")
        print(f"  Avg Latency:  {row['latency_ms']:6.0f} ms")
        print(f"  Total Cost:   ${row['cost']:8.6f}")
        print(f"  JSON Success: {row['parse_rate']:5.0f}%")
        print(f"  Avg Tokens:   {row['total_tokens']:6.0f}")
        print()
    
    print("RECOMMENDATION:")
    print("-" * 70)
    
    # Find fastest model (with defensive checks)
    if not metrics['latency_ms'].isna().all() and len(metrics) > 0:
        fastest_idx = metrics['latency_ms'].idxmin()
        if pd.notna(fastest_idx):
            fastest = metrics.loc[fastest_idx, 'model']
            print(f"  Fastest:    {fastest}")
    
    # Find cheapest model
    if not metrics['cost'].isna().all() and len(metrics) > 0:
        cheapest_idx = metrics['cost'].idxmin()
        if pd.notna(cheapest_idx):
            cheapest = metrics.loc[cheapest_idx, 'model']
            print(f"  Cheapest:   {cheapest}")
    
    # Find most accurate (highest JSON success)
    if not metrics['parse_rate'].isna().all() and len(metrics) > 0:
        accurate_idx = metrics['parse_rate'].idxmax()
        if pd.notna(accurate_idx):
            accurate = metrics.loc[accurate_idx, 'model']
            print(f"  Most Accurate: {accurate}")
    
    print()
    print("For Thai product matching with cost control:")
    print("  → Primary: Claude Haiku 4.5 (speed + Thai + reasonable cost)")
    print("  → Backup: GPT OSS 120B (cost-free, validate Thai accuracy)")
    print("  → Reference: Claude Sonnet 4.5 (highest accuracy, higher cost)")

print("=" * 70)