# Manual Inference Logging Setup

## Summary

Manual logging has been added to `1-test-single-endpoint.py` because **pay-per-token Foundation Model endpoints don't support automatic inference table logging**.

## What Was Added

### 1. Manual Logging Table
- **Table Name:** `dev.t4_aa_items_mapping.llama_manual_inference_log`
- **Format:** Delta Lake (same as auto-logging tables)
- **Location:** Unity Catalog in your existing schema

### 2. Log Schema
Each request is logged with:
- `databricks_request_id` - Unique UUID for each request
- `timestamp_ms` - Timestamp in milliseconds
- `date` - Date partition for efficient queries
- `endpoint_name` - Name of the endpoint used
- `status_code` - HTTP status (200 = success, 400/500 = error)
- `execution_time_ms` - Latency in milliseconds
- `request` - Full request JSON (prompts, parameters)
- `response` - Full response JSON (includes model output)
- `error` - Error message (if request failed)
- `input_tokens` - Number of prompt tokens
- `output_tokens` - Number of completion tokens
- `total_tokens` - Total tokens used

### 3. Auto-Logging Points
Logging happens automatically after every prediction:
- **Cell 4:** Main product matching test
- **Cell 5:** PII guardrails test
- **Cell 7:** Batch test (5 items)

### 4. Query & Monitoring (Cell 6)
View logged requests with:
```sql
SELECT * FROM dev.t4_aa_items_mapping.llama_manual_inference_log
WHERE date >= CURRENT_DATE() - INTERVAL 1 DAY
ORDER BY timestamp_ms DESC
```

Cell 6 also shows summary statistics:
- Total requests
- Average latency
- Total tokens used
- Success/failure counts

## How to Use

1. **Open notebook in Databricks:** Upload `1-test-single-endpoint.py`

2. **Run Cell 1-3:** Setup and load data

3. **Run Cell 4:** Test endpoint (this will create the logging table and log first request)

4. **Run Cell 6:** Check logged data immediately (no 1-hour delay!)

5. **Run Cell 7:** Batch test 5 items (all logged automatically)

## Advantages Over Auto-Logging

✅ **Immediate visibility** - No 1-hour delay  
✅ **Works with pay-per-token endpoints** - No provisioned throughput needed  
✅ **Full control** - Customize what gets logged  
✅ **Same Delta format** - Compatible with Databricks monitoring tools  
✅ **Cost tracking** - Token usage logged per request  

## Query Examples

### Recent requests
```sql
SELECT databricks_request_id, timestamp_ms, status_code, execution_time_ms, total_tokens
FROM dev.t4_aa_items_mapping.llama_manual_inference_log
WHERE date = CURRENT_DATE()
ORDER BY timestamp_ms DESC
LIMIT 10
```

### Average latency by date
```sql
SELECT 
    date,
    COUNT(*) as requests,
    AVG(execution_time_ms) as avg_latency_ms,
    SUM(total_tokens) as total_tokens
FROM dev.t4_aa_items_mapping.llama_manual_inference_log
GROUP BY date
ORDER BY date DESC
```

### Failed requests
```sql
SELECT databricks_request_id, timestamp_ms, status_code, error
FROM dev.t4_aa_items_mapping.llama_manual_inference_log
WHERE status_code != 200
ORDER BY timestamp_ms DESC
```

## Notes

- Table is created automatically on first prediction
- All requests are logged in real-time (no delay)
- Uses Delta Lake for ACID transactions and time travel
- Compatible with Databricks monitoring and alerting tools
