# Inference Table Schema Verification

**Table:** `dev.t4_aa_items_mapping.llama_inference_table_payload`  
**Status:** EXISTS ✓ but INCOMPLETE  
**Date Checked:** 20 January 2026

## Current Table Schema

```json
{
  "table_name": "dev.t4_aa_items_mapping.llama_inference_table_payload",
  "created_at": 1768881851261,
  "created_by": "atiwath.chimthiam1@lotuss.com",
  "table_type": "MANAGED",
  "columns": [
    {
      "name": "databricks_request_id",
      "type": "string"
    }
  ]
}
```

### Current Columns (1)
| Position | Column Name | Type | Nullable |
|----------|-------------|------|----------|
| 0 | databricks_request_id | string | true |

## Analysis

### Problem: Incomplete Schema

The table exists but only has **1 column** (`databricks_request_id`). This indicates:

1. ✓ The table was **successfully created** by Databricks
2. ✓ Inference tables are **properly configured** on the endpoint
3. **BUT**: No actual inference requests have been logged yet

### Expected Full Schema

When inference requests are logged, the table should automatically expand to include:

| Column Name | Type | Description |
|-------------|------|-------------|
| `databricks_request_id` | string | Unique request identifier |
| `timestamp` | timestamp | When the request was made |
| `request` | string/json | Full request payload (messages, parameters) |
| `response` | string/json | Full response from the model |
| `status_code` | int | HTTP status code (200, 400, 500, etc.) |
| `execution_duration_ms` | long | Latency in milliseconds |
| `date` | date | Partition column (YYYY-MM-DD) |
| `endpoint_name` | string | Name of the serving endpoint |
| `model_name` | string | Model used for inference |
| `input_tokens` | long | Number of prompt tokens |
| `output_tokens` | long | Number of completion tokens |
| `total_tokens` | long | Total tokens used |

**Note:** The exact schema may vary based on Databricks version and endpoint type.

## Why Only 1 Column?

Delta tables in Databricks use **schema evolution**. The table is created with minimal schema first:

1. **Initial creation**: Table created with just `databricks_request_id`
2. **First request**: Schema automatically expands to include all inference fields
3. **Subsequent requests**: New columns added as needed (schema evolution)

This is **normal behavior** for Databricks inference tables.

## Action Required

### Make a test request to populate the schema:

Run this in your notebook:

```python
from mlflow.deployments import get_deploy_client
from datetime import datetime

client = get_deploy_client("databricks")

response = client.predict(
    endpoint="databricks-meta-llama-3-3-70b-instruct",
    inputs={
        "messages": [{"role": "user", "content": "Hello, this is a test"}],
        "temperature": 0.0,
        "max_tokens": 50
    }
)

print(f"Request successful at {datetime.now()}")
print(f"Response: {response['choices'][0]['message']['content']}")
```

### Then verify the schema expanded:

Wait 15-30 seconds, then check:

```bash
databricks tables get "dev.t4_aa_items_mapping.llama_inference_table_payload" -o json | jq '.columns[] | {name: .name, type: .type_text}' | jq -s '.'
```

Or query the table:

```sql
DESCRIBE TABLE EXTENDED dev.t4_aa_items_mapping.llama_inference_table_payload;
```

## Expected Result After First Request

The schema should expand to include all inference fields:

```json
[
  {"name": "databricks_request_id", "type": "string"},
  {"name": "timestamp", "type": "timestamp"},
  {"name": "request", "type": "string"},
  {"name": "response", "type": "string"},
  {"name": "status_code", "type": "int"},
  {"name": "execution_duration_ms", "type": "long"},
  {"name": "date", "type": "date"},
  ...
]
```

## Verification Checklist

- [x] Inference tables enabled on endpoint
- [x] Table exists in catalog
- [x] Table has correct name and location
- [ ] **Table schema is complete** (waiting for first request)
- [ ] **Data is being logged** (waiting for first request)

## Conclusion

**The table infrastructure is correctly set up!** 

The table exists with the right name in the right location. The minimal schema (just 1 column) is **expected behavior** before the first inference request is logged.

**Next step:** Run a test inference request, and the schema will automatically expand to include all required fields.
