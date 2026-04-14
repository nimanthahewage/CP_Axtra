# Databricks notebook source
# MAGIC %md
# MAGIC # 2. Compare All 3 Endpoints - Thai Product Matching
# MAGIC 
# MAGIC **Purpose:** Compare 3 Foundation Model APIs for Thai language product matching with cost control
# MAGIC 
# MAGIC ## What This Tests:
# MAGIC - Thai language product matching accuracy across 3 models
# MAGIC - Response quality and JSON parsing success rate
# MAGIC - Performance comparison (latency, tokens, cost)
# MAGIC - Cost-controlled guardrails validation
# MAGIC - Side-by-side model comparison
# MAGIC 
# MAGIC ## Endpoints Being Tested:
# MAGIC 1. **Claude Haiku 4.5** - Fast + Thai language support (Primary recommendation)
# MAGIC 2. **GPT OSS 120B** - Open-source alternative (Cost-free)
# MAGIC 3. **Claude Sonnet 4.5** - Highest accuracy baseline (OR Llama 70B for cost baseline)
# MAGIC 
# MAGIC ## Cost Control Features:
# MAGIC - Input limited to 4K chars (~1K tokens)
# MAGIC - Output limited to 300 tokens
# MAGIC - Max 50 candidates per request
# MAGIC - PII detection and validation
# MAGIC - Manual inference table logging for all models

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
        "recommended_for": "Speed + Thai language (PRIMARY)"
    },
    "gpt_oss": {
        "name": "databricks-gpt-oss-120b",
        "display": "GPT OSS 120B",
        "cost_per_1m_in": 0.0,
        "cost_per_1m_out": 0.0,
        "recommended_for": "Cost-free open source"
    },
    "claude_sonnet": {
        "name": "databricks-claude-sonnet-4-5",
        "display": "Claude Sonnet 4.5",
        "cost_per_1m_in": 3.00,
        "cost_per_1m_out": 15.00,
        "recommended_for": "Highest accuracy"
    }
}

# Unified inference logging table (all models log to same table)
INFERENCE_TABLE = "dev.t4_aa_items_mapping.llama_inference_table_payload"

print("Setup complete - Testing 3 Endpoints")
print("=" * 70)
for key, config in endpoints_config.items():
    print(f"{config['display']:20s} → {config['recommended_for']}")
print("=" * 70)
print(f"Unified logging table: {INFERENCE_TABLE}")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1.5 Manual Inference Logging Helper

# COMMAND ----------

def log_inference_request(endpoint_name, request_data, response_data, start_time, end_time, status_code=200, error_msg=None):
    """Log inference request and response to unified table - ALL MODELS"""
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
        
        # Define explicit schema for the DataFrame
        schema = StructType([
            StructField("databricks_request_id", StringType(), False),
            StructField("timestamp_ms", LongType(), False),
            StructField("date", StringType(), False),
            StructField("endpoint_name", StringType(), False),
            StructField("status_code", IntegerType(), False),
            StructField("execution_time_ms", LongType(), False),
            StructField("request", StringType(), True),
            StructField("response", StringType(), True),
            StructField("error", StringType(), True),
            StructField("input_tokens", IntegerType(), False),
            StructField("output_tokens", IntegerType(), False),
            StructField("total_tokens", IntegerType(), False)
        ])
        
        # Create log entry
        log_data = [(
            request_id,
            timestamp_ms,
            start_time.date().isoformat(),
            endpoint_name,
            status_code,
            execution_time_ms,
            json.dumps(request_data),
            json.dumps(response_data) if response_data else None,
            error_msg,
            input_tokens,
            output_tokens,
            total_tokens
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
        'phone': r'\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b',
        'ssn': r'\b\d{3}-\d{2}-\d{4}\b',
        'credit_card': r'\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b'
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
print(f"  PII detection: Enabled (email, phone, SSN, credit card)")

# COMMAND ----------

# Load candidate data
df_candidates = spark.table("dev.t4_aa_items_mapping.dbk_sample_candidates")

# Select 3 different items for comprehensive testing
df_sample_items = df_candidates.select("item_id", "item_name").distinct().limit(3)

print("Test Dataset:")
print(f"Items to test: {df_sample_items.count()}")
print()

df_sample_items.display()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Build Test Cases

# COMMAND ----------

# Create test cases from sample items
test_cases = []

for item_row in df_sample_items.collect():
    item_id = item_row["item_id"]
    item_name = item_row["item_name"]
    
    # Get candidates for this item
    df_item_candidates = df_candidates.filter(F.col("item_id") == item_id).limit(5)
    candidates_list = []
    
    for cand_row in df_item_candidates.collect():
        candidates_list.append({
            "id": cand_row["candidate_id"],
            "name": cand_row["candidate_name"],
            "brand": cand_row.get("candidate_brand", "Unknown"),
            "score": float(cand_row.get("similarity_score", 0.0))
        })
    
    test_cases.append({
        "item_id": item_id,
        "item_name": item_name,
        "candidates": candidates_list
    })

print(f"SUCCESS: Created {len(test_cases)} test cases")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Define Product Matching Prompt

# COMMAND ----------

def create_matching_prompt(item_name, candidates):
    """Create standardized product matching prompt"""
    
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

print("Sample Prompt:")
print("=" * 70)
print(test_prompt[1]["content"][:400] + "...")
print("=" * 70)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Run Testing

# COMMAND ----------

print("Running Product Matching Test")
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
    
    print(f"  {ENDPOINT_DISPLAY}...", end=" ")
    
    try:
        start_time = datetime.now()
        
        # Make prediction
        response = client.predict(
            endpoint=ENDPOINT_NAME,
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
        cost = (prompt_tokens * COST_PER_1K_IN / 1000) + \
               (completion_tokens * COST_PER_1K_OUT / 1000)
        
        # Try to parse JSON response
        try:
            parsed_response = json.loads(content)
            matched_id = parsed_response.get("matched_id")
            confidence = parsed_response.get("confidence")
            reason = parsed_response.get("reason", "")
            parse_success = True
        except:
            matched_id = None
            confidence = None
            reason = content[:100]
            parse_success = False
        
        result = {
            "item_id": item_id,
            "item_name": item_name,
            "model": ENDPOINT_DISPLAY,
            "endpoint": ENDPOINT_NAME,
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
        
        print(f"SUCCESS: {latency_ms:.0f}ms, ${cost:.4f}")
        if parse_success:
            print(f"    Matched: {matched_id} (confidence: {confidence})")
        else:
            print(f"    WARNING: Response not valid JSON")
        
    except Exception as e:
        result = {
            "item_id": item_id,
            "item_name": item_name,
            "model": ENDPOINT_DISPLAY,
            "endpoint": ENDPOINT_NAME,
            "error": str(e),
            "success": False
        }
        print(f"ERROR: {str(e)[:50]}")
    
    all_results.append(result)
    
    # Small delay between requests
    time.sleep(0.5)

print("\n" + "=" * 70)
print("Testing complete")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. Results Analysis

# COMMAND ----------

# Convert to DataFrame
df_results = pd.DataFrame(all_results)

# Filter successful results
df_success = df_results[df_results['success'] == True].copy()

print("RESULTS SUMMARY")
print("=" * 70)
print(f"Total requests:      {len(df_results)}")
print(f"Successful:          {len(df_success)}")
print(f"Failed:              {len(df_results) - len(df_success)}")
print()

if len(df_success) > 0:
    # Performance summary
    print("PERFORMANCE SUMMARY")
    print("-" * 70)
    
    avg_latency = df_success['latency_ms'].mean()
    min_latency = df_success['latency_ms'].min()
    max_latency = df_success['latency_ms'].max()
    avg_tokens = df_success['total_tokens'].mean()
    
    print(f"Average latency:     {avg_latency:.0f} ms")
    print(f"Min/Max latency:     {min_latency:.0f} / {max_latency:.0f} ms")
    print(f"Average tokens:      {avg_tokens:.0f}")
    print()
    
    # Cost summary
    print("COST SUMMARY")
    print("-" * 70)
    
    total_cost = df_success['cost'].sum()
    avg_cost = df_success['cost'].mean()
    
    print(f"Total cost:          ${total_cost:.4f}")
    print(f"Average cost/item:   ${avg_cost:.4f}")
    
    print()
    
    # Response parsing success
    print(" MATCHING ACCURACY")
    print("-" * 70)
    
    for model in df_success['model'].unique():
        model_data = df_success[df_success['model'] == model]
        parsed = model_data['parse_success'].sum()
        total = len(model_data)
        
        print(f"{model:20s} Valid JSON: {parsed}/{total} ({parsed/total*100:.0f}%)")

print("=" * 70)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 7. Side-by-Side Comparison

# COMMAND ----------

print("DETAILED RESULTS")
print("=" * 70)

for item_id in df_success['item_id'].unique():
    item_name = df_success[df_success['item_id'] == item_id]['item_name'].iloc[0]
    
    print(f"\nItem: {item_name}")
    print("-" * 70)
    
    item_results = df_success[df_success['item_id'] == item_id]
    
    for _, row in item_results.iterrows():
        print(f"Matched ID:  {row['matched_id']}")
        print(f"Confidence:  {row['confidence']}")
        print(f"Latency:     {row['latency_ms']:.0f} ms")
        print(f"Cost:        ${row['cost']:.4f}")
        print(f"Reason:      {row['reason'][:80]}")

print("\n" + "=" * 70)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 8. Detailed Results Table

# COMMAND ----------

# Show full results in a table
display_columns = [
    'item_name', 'matched_id', 'confidence', 
    'latency_ms', 'total_tokens', 'cost', 'parse_success'
]

df_display = df_success[display_columns].copy()
df_display['latency_ms'] = df_display['latency_ms'].round(0)
df_display['cost'] = df_display['cost'].round(6)

df_display

# COMMAND ----------

# MAGIC %md
# MAGIC ## 9. Check Inference Table

# COMMAND ----------

print(" CHECKING INFERENCE TABLES")
print("=" * 70)

inference_tables = {
    "gpt4o": "cpaxtra_ai.product_matching.gpt4o_inference_table",
    "llama": "cpaxtra_ai.product_matching.llama_inference_table",
    "gemini": "cpaxtra_ai.product_matching.gemini_inference_table"
}

for model_key, table_name in inference_tables.items():
    print(f"\n {endpoints_config[model_key]['display']}")
    print(f"   Table: {table_name}")
    
    try:
        count_result = spark.sql(f"""
            SELECT COUNT(*) as count 
            FROM {table_name} 
            WHERE date = CURRENT_DATE()
        """).collect()
        
        count = count_result[0]['count']
        print(f"   SUCCESS: Records today: {count}")
        
        if count > 0:
            # Show latest request
            latest = spark.sql(f"""
                SELECT 
                    timestamp,
                    status_code,
                    execution_duration_ms
                FROM {table_name}
                WHERE date = CURRENT_DATE()
                ORDER BY timestamp DESC
                LIMIT 1
            """).collect()[0]
            
            print(f"   Latest request:")
            print(f"      Time: {latest['timestamp']}")
            print(f"      Status: {latest['status_code']}")
            print(f"      Duration: {latest['execution_duration_ms']}ms")
        
    except Exception as e:
        error_msg = str(e)
        if "not found" in error_msg.lower():
            print(f"   WARNING: Table not configured")
        else:
            print(f"   ERROR: Error: {error_msg[:50]}")

print("\n" + "=" * 70)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 11. Cost Projection

# COMMAND ----------

print(" COST PROJECTION FOR FULL DATASET")
print("=" * 70)

# Get total items in dataset
total_items = spark.table("dev.t4_aa_items_mapping.dbk_sample_data").count()

print(f"Dataset size: {total_items:,} items")
print()

if len(df_success) > 0:
    # Calculate average cost per item per model
    avg_costs = df_success.groupby('model')['cost'].mean()
    
    print("Projected costs for full dataset:")
    print("-" * 70)
    
    for model, avg_cost in avg_costs.items():
        projected_cost = avg_cost * total_items
        print(f"{model:20s} ${projected_cost:>10,.2f}  (${avg_cost:.4f}/item)")
    
    print("-" * 70)
    
    # Total cost for all 3 models
    total_cost_per_item = avg_costs.sum()
    total_cost_all_models = total_cost_per_item * total_items
    
    print(f"{'ALL MODELS':20s} ${total_cost_all_models:>10,.2f}  (${total_cost_per_item:.4f}/item)")
    print()
    
    # Time projection
    avg_latency = df_success['latency_ms'].mean() / 1000  # seconds
    total_time_seconds = avg_latency * total_items * len(endpoints_config)
    total_time_minutes = total_time_seconds / 60
    total_time_hours = total_time_minutes / 60
    
    print(f"Projected time (sequential):")
    print(f"  {total_time_hours:.1f} hours ({total_time_minutes:.0f} minutes)")

print("=" * 70)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Final Summary
# MAGIC 
# MAGIC ### What Was Tested:
# MAGIC 1. Databricks Meta Llama 3.3 70B endpoint with product matching
# MAGIC 2. Response quality and JSON parsing success rate
# MAGIC 3. Performance metrics (latency, tokens, cost)
# MAGIC 4. Inference table logging
# MAGIC 5. Cost projections for full dataset
# MAGIC 
# MAGIC ### Next Steps:
# MAGIC - Review inference tables in Unity Catalog
# MAGIC - Set up Lakeview dashboard for monitoring
# MAGIC - Configure alerts for failed requests
# MAGIC - Integrate guardrails (PII detection, safety filters)
# MAGIC - Implement this endpoint in production matching workflow
# MAGIC 
# MAGIC ### Notes:
# MAGIC - This notebook previously compared 3 endpoints (commented out above)
# MAGIC - For future multi-model comparison, uncomment the ensemble voting sections
# MAGIC - Current focus is on validating single endpoint functionality
