from mlflow.deployments import get_deploy_client
from datetime import datetime
import json
import uuid

# Make prediction
client = get_deploy_client("databricks")
ENDPOINT_NAME = "databricks-meta-llama-3-3-70b-instruct"

print("Making test prediction...")
start_time = datetime.now()

response = client.predict(
    endpoint=ENDPOINT_NAME,
    inputs={
        "messages": [{"role": "user", "content": "What is 10+10? Answer with just the number."}],
        "temperature": 0.0,
        "max_tokens": 5
    }
)

end_time = datetime.now()
latency_ms = (end_time - start_time).total_seconds() * 1000

print(f"Response: {response['choices'][0]['message']['content']}")
print(f"Latency: {latency_ms:.0f} ms")
print(f"Tokens: {response['usage']['total_tokens']}")

# Prepare log data
request_id = str(uuid.uuid4())
timestamp_ms = int(start_time.timestamp() * 1000)
execution_time_ms = int((end_time - start_time).total_seconds() * 1000)
usage = response.get('usage', {})

log_entry = {
    "databricks_request_id": request_id,
    "timestamp_ms": timestamp_ms,
    "date": start_time.date().isoformat(),
    "endpoint_name": ENDPOINT_NAME,
    "status_code": 200,
    "execution_time_ms": execution_time_ms,
    "request": json.dumps({"messages": [{"role": "user", "content": "What is 10+10? Answer with just the number."}]}),
    "response": json.dumps(response),
    "error": None,
    "input_tokens": usage.get('prompt_tokens', 0),
    "output_tokens": usage.get('completion_tokens', 0),
    "total_tokens": usage.get('total_tokens', 0)
}

# Print log data for manual insertion
print("\n" + "="*70)
print("LOG DATA (for manual insertion):")
print("="*70)
print(json.dumps(log_entry, indent=2))
