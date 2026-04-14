# Databricks notebook source
# MAGIC %md
# MAGIC # Quick Test: Manual Inference Logging
# MAGIC 
# MAGIC This is a minimal test to verify manual logging works

# COMMAND ----------

from mlflow.deployments import get_deploy_client
import json
from datetime import datetime
import uuid

# Setup
client = get_deploy_client("databricks")
ENDPOINT_NAME = "databricks-meta-llama-3-3-70b-instruct"
INFERENCE_TABLE = "dev.t4_aa_items_mapping.llama_inference_table_payload"

print(f"Endpoint: {ENDPOINT_NAME}")
print(f"Logging to: {INFERENCE_TABLE}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Test 1: Make a prediction

# COMMAND ----------

# Make a simple test prediction
start_time = datetime.now()

response = client.predict(
    endpoint=ENDPOINT_NAME,
    inputs={
        "messages": [{"role": "user", "content": "What is 5+5? Answer with just the number."}],
        "temperature": 0.0,
        "max_tokens": 5
    }
)

end_time = datetime.now()
latency_ms = (end_time - start_time).total_seconds() * 1000

print(f"Response: {response['choices'][0]['message']['content']}")
print(f"Latency: {latency_ms:.0f} ms")
print(f"Tokens: {response['usage']['total_tokens']}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Test 2: Log the request manually

# COMMAND ----------

# Create log entry
request_id = str(uuid.uuid4())
timestamp_ms = int(start_time.timestamp() * 1000)
execution_time_ms = int((end_time - start_time).total_seconds() * 1000)

usage = response.get('usage', {})

log_data = [{
    "databricks_request_id": request_id,
    "timestamp_ms": timestamp_ms,
    "date": start_time.date().isoformat(),
    "endpoint_name": ENDPOINT_NAME,
    "status_code": 200,
    "execution_time_ms": execution_time_ms,
    "request": json.dumps({"messages": [{"role": "user", "content": "What is 5+5? Answer with just the number."}]}),
    "response": json.dumps(response),
    "error": None,
    "input_tokens": usage.get('prompt_tokens', 0),
    "output_tokens": usage.get('completion_tokens', 0),
    "total_tokens": usage.get('total_tokens', 0)
}]

# Create DataFrame and save to table
log_df = spark.createDataFrame(log_data)
log_df.write.format("delta").mode("append").saveAsTable(INFERENCE_TABLE)

print(f"✓ Logged request to {INFERENCE_TABLE}")
print(f"  Request ID: {request_id}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Test 3: Query the logged data

# COMMAND ----------

# Check table exists and has data
df_check = spark.sql(f"""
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
    FROM {INFERENCE_TABLE}
    ORDER BY timestamp_ms DESC
    LIMIT 5
""")

print(f"✓ Table exists: {INFERENCE_TABLE}")
print(f"  Total rows: {df_check.count()}")
print()
print("Recent logged requests:")
df_check.display()

# COMMAND ----------

# MAGIC %md
# MAGIC ## Test 4: Summary Statistics

# COMMAND ----------

summary = spark.sql(f"""
    SELECT 
        COUNT(*) as total_requests,
        AVG(execution_time_ms) as avg_latency_ms,
        SUM(total_tokens) as total_tokens_used,
        MIN(timestamp_ms) as first_request_ts,
        MAX(timestamp_ms) as last_request_ts
    FROM {INFERENCE_TABLE}
""")

print("Summary Statistics:")
summary.display()

# COMMAND ----------

# MAGIC %md
# MAGIC ## SUCCESS! 
# MAGIC 
# MAGIC If you see data above, manual logging is working correctly.
# MAGIC 
# MAGIC Now you can run the full test notebook: `1-test-single-endpoint.py`
