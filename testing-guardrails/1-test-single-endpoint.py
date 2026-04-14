# Databricks notebook source
# MAGIC %md
# MAGIC # 1. Test Endpoint with Product Matching Data
# MAGIC 
# MAGIC **Purpose:** Test Databricks Meta Llama 3.3 70B endpoint with real product matching data
# MAGIC 
# MAGIC ## What This Tests:
# MAGIC - Product matching prompt structure
# MAGIC - Guardrails (if configured)
# MAGIC - Inference table auto-logging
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
from pyspark.sql.types import StructType, StructField, StringType, IntegerType, LongType, TimestampType
import uuid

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
# MAGIC ## 2. Load Sample Data

# COMMAND ----------

# Load candidate data (read-only)
df_candidates = spark.table("dev.t4_aa_items_mapping.dbk_sample_candidates")

# Take a small sample for testing (first item with its candidates)
sample_item = df_candidates.select("item_id").limit(1).collect()[0]["item_id"]
df_sample = df_candidates.filter(F.col("item_id") == sample_item).limit(5)

print(f"Testing with item: {sample_item}")
print(f"Number of candidates: {df_sample.count()}")
print()

# Convert to Pandas for easier manipulation
df_test = df_sample.toPandas()
df_test.head()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Build Product Matching Prompt

# COMMAND ----------

# Get item details
item_name = df_test.iloc[0]['item_name']
item_brand = df_test.iloc[0].get('item_brand', 'Unknown')

# Build candidates list
candidates = []
for idx, row in df_test.iterrows():
    candidate_info = {
        "id": row['candidate_id'],
        "name": row['candidate_name'],
        "brand": row.get('candidate_brand', 'Unknown'),
        "score": row.get('similarity_score', 0.0)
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
        
        # Calculate cost (GPT-4o pricing)
        prompt_tokens = usage.get('prompt_tokens', 0)
        completion_tokens = usage.get('completion_tokens', 0)
        cost = (prompt_tokens * 0.0025 / 1000) + (completion_tokens * 0.01 / 1000)
        
        print(f"   Estimated cost: ${cost:.4f}")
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
    print(f"ERROR: ERROR: {e}")
    print(f"\nFull error details:")
    print(str(e))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Test with PII Data (Guardrails Test)

# COMMAND ----------

print(" Testing Guardrails: PII Detection")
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
    
    # If PII guardrails are enabled, this should be blocked
    print("WARNING: Request went through - PII guardrails may not be enabled")
    print(f"Response: {response['choices'][0]['message']['content'][:100]}")
    
except Exception as e:
    error_msg = str(e)
    end_time = datetime.now()
    log_inference_request(ENDPOINT_NAME, request_data, None, start_time, end_time, status_code=400, error_msg=error_msg)
    
    if "pii" in error_msg.lower() or "blocked" in error_msg.lower():
        print("SUCCESS: PII Guardrail WORKING - Request was blocked!")
        print(f"   Error: {error_msg}")
    else:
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
    # Try to read the manual inference table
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
        df_inference.display()
        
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
        summary.display()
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

print(" Running batch test with 5 items...")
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
    
    print(f"\n Testing item: {item_name}")
    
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
        print(f"   ERROR: Error: {e}")
    
    batch_results.append(result)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 8. Batch Results Summary

# COMMAND ----------

df_results = pd.DataFrame(batch_results)

print(" BATCH TEST SUMMARY")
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
# MAGIC ### What You Tested:
# MAGIC 1. SUCCESS: Single endpoint connectivity
# MAGIC 2. SUCCESS: Product matching prompt structure
# MAGIC 3. SUCCESS: PII guardrails (if configured)
# MAGIC 4. SUCCESS: Inference table logging (if configured)
# MAGIC 5. SUCCESS: Batch processing performance
# MAGIC 
# MAGIC ### Next Steps:
# MAGIC - If successful → Run `2-test-all-endpoints-comparison.py`
# MAGIC - If guardrails not working → Configure AI Gateway features on endpoint
# MAGIC - If inference tables missing → Enable payload logging on endpoint
# MAGIC 
# MAGIC ### Observations to Document:
# MAGIC - Average latency per request
# MAGIC - Token usage patterns
# MAGIC - Cost per product match
# MAGIC - Any guardrail blocks or warnings
