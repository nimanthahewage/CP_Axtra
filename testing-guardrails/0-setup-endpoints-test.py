# Databricks notebook source
# MAGIC %md
# MAGIC # 0. Endpoint Setup & Connectivity Test
# MAGIC 
# MAGIC **Purpose:** Verify that Databricks Meta Llama 3.3 70B endpoint is configured and accessible
# MAGIC 
# MAGIC ## What This Tests:
# MAGIC - Endpoint connectivity
# MAGIC - Response validation
# MAGIC - Basic inference functionality
# MAGIC 
# MAGIC ## Endpoint Configuration:
# MAGIC - Using: `databricks-meta-llama-3-3-70b-instruct`
# MAGIC - URL: `https://adb-7239123691674759.19.azuredatabricks.net/serving-endpoints/databricks-meta-llama-3-3-70b-instruct/invocations`

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Import Required Libraries

# COMMAND ----------

from mlflow.deployments import get_deploy_client
import json
from datetime import datetime

print("Imports loaded successfully")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Endpoint Configuration

# COMMAND ----------

# Endpoint configuration
ENDPOINT_NAME = "databricks-meta-llama-3-3-70b-instruct"
ENDPOINT_URL = "https://adb-7239123691674759.19.azuredatabricks.net/serving-endpoints/databricks-meta-llama-3-3-70b-instruct/invocations"

print("Endpoint Configuration:")
print(f"  Name: {ENDPOINT_NAME}")
print(f"  URL:  {ENDPOINT_URL}")

# Note: This is a Databricks Foundation Model endpoint
# No API keys required - uses workspace authentication

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Check Endpoint Status

# COMMAND ----------

# Initialize Databricks Model Serving client
client = get_deploy_client("databricks")

print("Checking Endpoint Status:")
print("=" * 70)

try:
    # Get endpoint info
    endpoint_info = client.get_endpoint(ENDPOINT_NAME)
    state = endpoint_info.get("state", {}).get("ready", "UNKNOWN")
    
    print(f"Endpoint: {ENDPOINT_NAME}")
    print(f"Status:   {state}")
    
    if state == "READY":
        print("\nEndpoint is ready for testing")
    else:
        print(f"\nWarning: Endpoint state is {state}")
        print("Wait for endpoint to be READY before proceeding")
        
except Exception as e:
    print(f"Error checking endpoint: {e}")
    print("\nPlease verify:")
    print(f"  1. Endpoint exists: {ENDPOINT_NAME}")
    print("  2. You have access to this endpoint")
    print("  3. Endpoint URL is correct")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Test Basic Endpoint Connectivity

# COMMAND ----------

# Simple test message
test_messages = [
    {"role": "user", "content": "Say 'hello' and nothing else."}
]

print("Testing Endpoint Connectivity")
print("=" * 70)

try:
    start_time = datetime.now()
    
    # Make prediction
    response = client.predict(
        endpoint=ENDPOINT_NAME,
        inputs={
            "messages": test_messages,
            "temperature": 0.0,
            "max_tokens": 10
        }
    )
    
    end_time = datetime.now()
    latency_ms = (end_time - start_time).total_seconds() * 1000
    
    # Extract response
    if "choices" in response:
        content = response["choices"][0]["message"]["content"]
        tokens_used = response.get("usage", {})
        
        print("\nSUCCESS: Endpoint is responding")
        print(f"Response:  {content}")
        print(f"Latency:   {latency_ms:.0f} ms")
        print(f"Tokens:    {tokens_used}")
        
        test_success = True
    else:
        print("\nWarning: Unexpected response format")
        print(json.dumps(response, indent=2))
        test_success = False
        
except Exception as e:
    print(f"\nERROR: {e}")
    test_success = False

print("\n" + "=" * 70)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Test Results Summary

# COMMAND ----------

print("ENDPOINT TEST SUMMARY")
print("=" * 70)

if test_success:
    print("Status: WORKING")
    print("\nThe endpoint is ready for use.")
    print("You can proceed to test with product matching data.")
else:
    print("Status: FAILED")
    print("\nTroubleshooting steps:")
    print("  1. Check if endpoint exists in Serving > Endpoints")
    print("  2. Verify you have access to the endpoint")
    print("  3. Check endpoint logs for errors")
    print("  4. Confirm endpoint URL is correct")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. Check Inference Tables Configuration (Optional)

# COMMAND ----------

print("Checking Inference Tables Configuration")
print("=" * 70)

try:
    endpoint_info = client.get_endpoint(ENDPOINT_NAME)
    config = endpoint_info.get("config", {})
    inference_config = config.get("inference_table_config", {})
    
    if inference_config:
        catalog = inference_config.get("catalog_name", "N/A")
        schema = inference_config.get("schema_name", "N/A")
        prefix = inference_config.get("table_name_prefix", "N/A")
        
        print("Inference tables are configured:")
        print(f"  Table: {catalog}.{schema}.{prefix}_*")
    else:
        print("Inference tables are not configured")
        print("\nTo enable inference tables:")
        print("  1. Edit the endpoint in UI")
        print("  2. Enable 'Inference tables'")
        print("  3. Set catalog: cpaxtra_ai")
        print("  4. Set schema: product_matching")
        print("  5. Set prefix: llama_inference")
except Exception as e:
    print(f"Could not check inference table config: {e}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Next Steps
# MAGIC 
# MAGIC If all tests passed:
# MAGIC 1. Run `1-test-single-endpoint.py` to test with product matching data
# MAGIC 2. Monitor inference tables for request logging
# MAGIC 
# MAGIC If tests failed:
# MAGIC - Check endpoint exists in UI (Serving > Endpoints)
# MAGIC - Verify endpoint URL is correct
# MAGIC - Check endpoint logs for detailed errors
