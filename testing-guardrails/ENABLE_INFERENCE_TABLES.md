# How to Enable Inference Tables for Your Endpoint

## Current Issue
Your endpoint `databricks-meta-llama-3-3-70b-instruct` is working perfectly and generating responses, but **inference tables are not configured**, so requests are not being logged.

## Solution: Configure Inference Tables

### Option 1: Via Databricks UI (Recommended)

1. **Navigate to the endpoint:**
   - Go to: **Serving > Endpoints**
   - Click on: `databricks-meta-llama-3-3-70b-instruct`

2. **Edit endpoint configuration:**
   - Click **"Edit"** button
   - Scroll to **"Inference tables"** section
   - Toggle **"Enable inference tables"** to ON

3. **Configure table location:**
   ```
   Catalog:        dev
   Schema:         t4_aa_items_mapping
   Table prefix:   llama_inference_table
   ```

4. **Save changes:**
   - Click **"Update"**
   - Wait for endpoint to update (should stay in READY state)

### Option 2: Via Databricks CLI

```bash
databricks serving-endpoints update \
  --name "databricks-meta-llama-3-3-70b-instruct" \
  --config '{
    "inference_table_config": {
      "catalog_name": "dev",
      "schema_name": "t4_aa_items_mapping",
      "table_name_prefix": "llama_inference_table"
    }
  }'
```

## Expected Result

After enabling, Databricks will automatically create:

**Table:** `dev.t4_aa_items_mapping.llama_inference_table_payload`

This table will contain:
- `request_id` - Unique identifier for each request
- `timestamp` - When the request was made
- `request` - Full request payload (messages, parameters)
- `response` - Full response from the model
- `status_code` - HTTP status code
- `execution_duration_ms` - Latency in milliseconds
- `date` - Partition column (for efficient queries)

## Verify It's Working

After enabling, run this query:

```sql
SELECT 
    request_id,
    timestamp,
    status_code,
    execution_duration_ms,
    date
FROM dev.t4_aa_items_mapping.llama_inference_table_payload
WHERE date = CURRENT_DATE()
ORDER BY timestamp DESC
LIMIT 10
```

You should see records appearing for each request you make to the endpoint.

## Important Notes

1. **Inference tables are created automatically** after the first request post-configuration
2. **There's a slight delay** (few seconds) before records appear in the table
3. **Data is partitioned by date** for efficient querying
4. **Tables follow naming convention:** `{prefix}_payload`, `{prefix}_request`, `{prefix}_response`

## Why This Happened

Foundation Model endpoints (like Meta Llama) do NOT have inference tables enabled by default. You must explicitly configure them. This is different from External Model endpoints which may have them pre-configured.

## Next Steps After Enabling

1. Re-run your test notebook
2. Check the inference table for logged requests
3. Set up monitoring queries for:
   - Request volume
   - Latency trends
   - Error rates
   - Token usage patterns
