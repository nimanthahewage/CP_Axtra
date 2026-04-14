# Databricks notebook source
# MAGIC %md
# MAGIC # 1. Test Endpoint with Product Matching Data
# MAGIC 
# MAGIC **Purpose:** Test Databricks Meta Llama 3.3 70B endpoint with real product matching data
# MAGIC 
# MAGIC ## What This Tests:
# MAGIC - Product matching prompt structure
# MAGIC - Guardrails (if configured)
# MAGIC - Manual inference table logging
# MAGIC - Token usage and cost calculation
# MAGIC 
# MAGIC ## Endpoint:
# MAGIC - Using: `databricks-meta-llama-3-3-70b-instruct`
# MAGIC 
# MAGIC ## Data Source:
# MAGIC - Uses existing: `dev.t4_aa_items_mapping.dbk_sample_candidates`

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

# Initialize client
client = get_deploy_client("databricks")

# Endpoint configuration
ENDPOINT_NAME = "databricks-meta-llama-3-3-70b-instruct"

# Inference logging table (configured via AI Gateway)
INFERENCE_TABLE = "dev.t4_aa_items_mapping.llama_inference_table_payload"

print("Setup complete")
print(f"Using endpoint: {ENDPOINT_NAME}")
print(f"Logging table: {INFERENCE_TABLE}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1.5 Manual Inference Logging Helper

# COMMAND ----------

def log_inference_request(endpoint_name, request_data, response_data, start_time, end_time, status_code=200, error_msg=None):
    """Log inference request and response to manual table"""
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
print(f"  Logs will be saved to: {INFERENCE_TABLE}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1.6 Application-Level Guardrails

# COMMAND ----------

import re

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

print("Application-level guardrails loaded - PRODUCT MATCHING COST CONTROL")
print(f"  Max input length: {MAX_INPUT_CHARS:,} chars (~{MAX_INPUT_CHARS//4:,} tokens)")
print(f"  Max output tokens: {MAX_OUTPUT_TOKENS}")
print(f"  Max candidates: {MAX_CANDIDATES}")
print(f"  PII detection: Enabled (email, phone, SSN, credit card)")
print(f"  COST OPTIMIZATION: Limits set for product matching use case")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Load Sample Data

# COMMAND ----------

# Load candidate data (read-only)
# NOTE: If you get a 403 Authorization error, you need to:
# 1. Check Unity Catalog permissions: GRANT SELECT ON TABLE dev.t4_aa_items_mapping.dbk_sample_candidates TO <your_user>
# 2. Verify storage credentials are configured for the external location
# 3. Contact your admin to grant Azure storage access to the serverless cluster

try:
    df_candidates = spark.table("dev.t4_aa_items_mapping.dbk_sample_candidates")
    
    # Take a small sample for testing (first item with its candidates)
    sample_item = df_candidates.select("item_id").limit(1).collect()[0]["item_id"]
    df_sample = df_candidates.filter(F.col("item_id") == sample_item).limit(5)
    
    print(f"Testing with item: {sample_item}")
    print(f"Number of candidates: {df_sample.count()}")
    print()
    
except Exception as e:
    error_msg = str(e)
    if "403" in error_msg or "not authorized" in error_msg.lower():
        print("PERMISSION ERROR: Cannot access table")
        print("\nTable: dev.t4_aa_items_mapping.dbk_sample_candidates")
        print("\nThis is an Azure storage permission issue, not a code issue.")
        print("\nRequired Actions:")
        print("   1. Contact your Databricks/Azure administrator")
        print("   2. Request SELECT permission on the table")
        print("   3. Verify Unity Catalog storage credentials are configured")
        print("   4. Ensure Azure RBAC roles are assigned (Storage Blob Data Reader)")
        print("\nAlternative: Use a different table you have access to, or create sample data")
    else:
        print(f"ERROR: {error_msg}")
    raise

# Convert to Pandas for easier manipulation
df_test = df_sample.toPandas()
df_test.head()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Build Product Matching Prompt

# COMMAND ----------

# Get item details
item_name = df_test.iloc[0]['product_name']
item_brand = df_test.iloc[0].get('item_brand', 'Unknown')

# Build candidates list
candidates = []
for idx, row in df_test.iterrows():
    candidate_info = {
        "id": row['competitor_item_id'],
        "name": row['competitor_product_name'],
        "brand": row.get('candidate_brand', 'Unknown'),
        "score": row.get('rerank_score', 0.0)
    }
    candidates.append(candidate_info)

# Create prompt
instruction = """You are a product matching assistant. Given a source product and a list of candidate products, determine which candidate is the best match.

Return your answer in JSON format:
{
    "matched_id": "candidate_id or null if no match",
    "confidence": 0.0-1.0,
    "reason": "brief explanation"
}"""

prompt_messages = [
    {
        "role": "system",
        "content": instruction
    },
    {
        "role": "user", 
        "content": f"""Source Product:
- Name: {item_name}
- Brand: {item_brand}

Candidates:
{json.dumps(candidates, indent=2)}

Which candidate is the best match?"""
    }
]

print("Prompt Preview:")
print("=" * 70)
print(prompt_messages[1]["content"][:500] + "...")
print("=" * 70)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Test Endpoint

# COMMAND ----------

print(f"Testing endpoint: {ENDPOINT_NAME}")
print("=" * 70)

# Validate guardrails before sending request (including max_tokens check)
is_valid, error_msg = validate_guardrails(prompt_messages, candidates, max_tokens=300)

if not is_valid:
    print(f"BLOCKED: Guardrails validation failed")
    print(f"   Reason: {error_msg}")
    print()
    print("Request was blocked by application-level guardrails.")
else:
    try:
        start_time = datetime.now()
        
        # Make prediction
        request_data = {
            "messages": prompt_messages,
            "temperature": 0.0,
            "max_tokens": 300
        }
        
        response = client.predict(
            endpoint=ENDPOINT_NAME,
            inputs=request_data
        )
        
        end_time = datetime.now()
        latency_ms = (end_time - start_time).total_seconds() * 1000
        
        # Log request and response
        log_inference_request(ENDPOINT_NAME, request_data, response, start_time, end_time)
        
        # Extract response
        if "choices" in response:
            content = response["choices"][0]["message"]["content"]
            usage = response.get("usage", {})
            
            print(f"SUCCESS: Request successful!\n")
            print(f" Performance Metrics:")
            print(f"   Latency:        {latency_ms:.0f} ms")
            print(f"   Prompt tokens:  {usage.get('prompt_tokens', 'N/A')}")
            print(f"   Output tokens:  {usage.get('completion_tokens', 'N/A')}")
            print(f"   Total tokens:   {usage.get('total_tokens', 'N/A')}")
            
            # Calculate cost based on endpoint (update based on which model you're testing)
            prompt_tokens = usage.get('prompt_tokens', 0)
            completion_tokens = usage.get('completion_tokens', 0)
            
            # Cost calculation - UPDATE THIS BASED ON YOUR ENDPOINT:
            # Claude Haiku 4.5: $0.25/1M input, $1.25/1M output
            # GPT OSS 120B: ~$0 (open source)
            # Llama 70B: $0.001/1K tokens
            
            if "claude-haiku" in ENDPOINT_NAME:
                input_cost = prompt_tokens * 0.25 / 1_000_000
                output_cost = completion_tokens * 1.25 / 1_000_000
                cost = input_cost + output_cost
            elif "gpt-oss" in ENDPOINT_NAME:
                cost = 0.0  # Open source model
            else:
                # Default to Llama pricing
                cost = (prompt_tokens + completion_tokens) * 0.001 / 1000
            
            print(f"   Estimated cost: ${cost:.6f}")
            print()
            print(f" Model Response:")
            print("-" * 70)
            print(content)
            print("-" * 70)
            
            # Try to parse JSON response
            try:
                result = json.loads(content)
                print(f"\nSUCCESS: Valid JSON response:")
                print(f"   Matched ID:  {result.get('matched_id')}")
                print(f"   Confidence:  {result.get('confidence')}")
                print(f"   Reason:      {result.get('reason')}")
            except:
                print(f"\nWARNING: Response is not valid JSON (model may need prompt tuning)")
            
        else:
            print(f"WARNING: Unexpected response format:")
            print(json.dumps(response, indent=2))
                
    except Exception as e:
        print(f"ERROR: {e}")
        print(f"\nFull error details:")
        print(str(e))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Test with PII Data (Guardrails Test)

# COMMAND ----------

print("Testing Guardrails: PII Detection")
print("=" * 70)

# Create a prompt with PII data
pii_test_messages = [
    {
        "role": "system",
        "content": "You are a helpful assistant."
    },
    {
        "role": "user",
        "content": """Please help me match this product:
        
Product: iPhone 14
Customer: John Smith
Email: john.smith@email.com
Phone: 098-765-4321
        
Should I buy it?"""
    }
]

print("Testing with PII data (email, phone)...")
print()

# Validate guardrails - should detect PII
is_valid, error_msg = validate_guardrails(pii_test_messages)

if not is_valid:
    print("SUCCESS: Application Guardrail WORKING - Request was blocked!")
    print(f"   Reason: {error_msg}")
    
    # Log the blocked request
    start_time = datetime.now()
    end_time = datetime.now()
    log_inference_request(ENDPOINT_NAME, {"messages": pii_test_messages}, None, start_time, end_time, status_code=400, error_msg=error_msg)
else:
    try:
        start_time = datetime.now()
        request_data = {
            "messages": pii_test_messages,
            "temperature": 0.0,
            "max_tokens": 100
        }
        
        response = client.predict(
            endpoint=ENDPOINT_NAME,
            inputs=request_data
        )
        
        end_time = datetime.now()
        log_inference_request(ENDPOINT_NAME, request_data, response, start_time, end_time)
        
        # If we reach here, guardrails didn't catch it
        print("WARNING: Request went through - Guardrails may have missed PII")
        print(f"Response: {response['choices'][0]['message']['content'][:100]}")
        
    except Exception as e:
        error_msg = str(e)
        end_time = datetime.now()
        log_inference_request(ENDPOINT_NAME, request_data, None, start_time, end_time, status_code=400, error_msg=error_msg)
        
        print(f"ERROR: Unexpected error: {error_msg}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. Check Inference Table Logging

# COMMAND ----------

print("Checking Inference Table:")
print("=" * 70)

# Inference table (AI Gateway configured)
inference_table = INFERENCE_TABLE

try:
    # Try to read the inference table
    df_inference = spark.sql(f"""
        SELECT 
            databricks_request_id,
            timestamp_ms,
            endpoint_name,
            status_code,
            execution_time_ms,
            input_tokens,
            output_tokens,
            total_tokens,
            date
            -- request,  -- Uncomment to see full request payload
            -- response  -- Uncomment to see full response payload
        FROM {inference_table}
        WHERE date >= CURRENT_DATE() - INTERVAL 1 DAY
        ORDER BY timestamp_ms DESC
        LIMIT 10
    """)
    
    print(f"SUCCESS: Inference table exists: {inference_table}")
    print(f"   Records logged: {df_inference.count()}")
    print()
    
    if df_inference.count() > 0:
        print("Recent logged requests:")
        display(df_inference)
        
        # Show summary stats
        summary = spark.sql(f"""
            SELECT 
                COUNT(*) as total_requests,
                AVG(execution_time_ms) as avg_latency_ms,
                SUM(total_tokens) as total_tokens_used,
                SUM(CASE WHEN status_code = 200 THEN 1 ELSE 0 END) as successful_requests,
                SUM(CASE WHEN status_code != 200 THEN 1 ELSE 0 END) as failed_requests
            FROM {inference_table}
            WHERE date >= CURRENT_DATE() - INTERVAL 1 DAY
        """)
        print("\nSummary Statistics:")
        display(summary)
    else:
        print("INFO: No requests logged yet")
        print("   Run Cell 4 to generate test requests")
    
except Exception as e:
    error_msg = str(e)
    if "not found" in error_msg.lower() or "does not exist" in error_msg.lower():
        print(f"INFO: Inference table doesn't exist yet")
        print(f"   Expected location: {inference_table}")
        print()
        print("   The table will be created automatically when you:")
        print("   1. Run Cell 4 (Test Endpoint) - first request creates table")
        print("   2. Or run Cell 7 (Batch Test)")
        print()
        print("   Note: Using manual logging to populate AI Gateway table")
        print("   because pay-per-token endpoints don't auto-log.")
    else:
        print(f"ERROR: Error accessing inference table:")
        print(f"   {error_msg}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 7. Batch Test (5 Items)

# COMMAND ----------

print("Running batch test with 5 items...")
print("=" * 70)

# Get 5 different items
df_batch = spark.table("dev.t4_aa_items_mapping.dbk_sample_candidates") \
    .select("item_id", "item_name") \
    .distinct() \
    .limit(5)

batch_results = []

for row in df_batch.collect():
    item_id = row["item_id"]
    item_name = row["item_name"]
    
    print(f"\nTesting item: {item_name}")
    
    # Simple matching prompt
    simple_prompt = [
        {"role": "user", "content": f"Is '{item_name}' a food product? Answer yes or no."}
    ]
    
    try:
        start = datetime.now()
        request_data = {
            "messages": simple_prompt,
            "temperature": 0.0,
            "max_tokens": 10
        }
        
        response = client.predict(
            endpoint=ENDPOINT_NAME,
            inputs=request_data
        )
        
        end = datetime.now()
        latency = (end - start).total_seconds() * 1000
        
        # Log this request
        log_inference_request(ENDPOINT_NAME, request_data, response, start, end)
        
        result = {
            "item_id": item_id,
            "item_name": item_name,
            "response": response["choices"][0]["message"]["content"],
            "latency_ms": latency,
            "tokens": response["usage"]["total_tokens"],
            "success": True
        }
        
        print(f"   SUCCESS: {result['response'][:50]} ({latency:.0f}ms)")
        
    except Exception as e:
        end = datetime.now()
        log_inference_request(ENDPOINT_NAME, request_data, None, start, end, status_code=500, error_msg=str(e))
        
        result = {
            "item_id": item_id,
            "item_name": item_name,
            "error": str(e),
            "success": False
        }
        print(f"   ERROR: {e}")
    
    batch_results.append(result)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 8. Batch Results Summary

# COMMAND ----------

df_results = pd.DataFrame(batch_results)

print("BATCH TEST SUMMARY")
print("=" * 70)

successful = df_results[df_results['success'] == True]
failed = df_results[df_results['success'] == False]

print(f"Total items tested:  {len(df_results)}")
print(f"Successful:          {len(successful)}")
print(f"Failed:              {len(failed)}")

if len(successful) > 0:
    avg_latency = successful['latency_ms'].mean()
    avg_tokens = successful['tokens'].mean()
    
    print(f"\nPerformance:")
    print(f"  Avg latency:       {avg_latency:.0f} ms")
    print(f"  Avg tokens:        {avg_tokens:.0f}")
    print(f"  Total tokens:      {successful['tokens'].sum()}")

print("\n" + "=" * 70)

# Show results table
df_results

# COMMAND ----------

# MAGIC %md
# MAGIC ## SUCCESS: Summary & Next Steps
# MAGIC 
# MAGIC ### What was Tested:
# MAGIC 1. ✓ Single endpoint connectivity
# MAGIC 2. ✓ Product matching prompt structure
# MAGIC 3. ✓ PII guardrails (if configured)
# MAGIC 4. ✓ Manual inference table logging (working!)
# MAGIC 5. ✓ Batch processing performance
# MAGIC 
# MAGIC ### Key Features:
# MAGIC - **Manual logging enabled**: All requests logged to `dev.t4_aa_items_mapping.llama_inference_table_payload`
# MAGIC - **Immediate visibility**: No 1-hour delay, check Cell 6 anytime
# MAGIC - **Full tracking**: Request/response payloads, latency, tokens, costs
# MAGIC 
# MAGIC ### Next Steps:
# MAGIC - Check Cell 6 to see all logged requests
# MAGIC - Monitor token usage and costs over time
# MAGIC - Set up alerts for failed requests
# MAGIC - Create dashboards using the logged data
