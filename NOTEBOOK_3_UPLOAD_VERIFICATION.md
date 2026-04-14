# Upload Verification - LLM Matching Notebook with MLflow

## ✅ Upload Successful

**Notebook Path:** `/Workspace/AI Factory/match_freshfood/product-matching-pipeline/3-llm-matching-with-gateway`

**Upload Details:**
- Status: ✅ Uploaded successfully
- Type: NOTEBOOK
- Language: PYTHON
- Modified: 2026-02-24 (just now)
- Location: Databricks workspace

---

## ✅ Workflow Compatibility Verified

### **1. Configuration Integration** ✅
```python
Line 31: %run ./0-setup-and-config
```
- Imports AI Gateway configuration
- Loads ENDPOINTS_CONFIG, DEFAULT_ENDPOINT
- Loads guardrails functions
- Loads OUTPUT_TABLES definitions

### **2. Data Pipeline Integration** ✅
```python
Line 122: df_candidates = spark.table(OUTPUT_TABLES['candidates'])
```
- Reads candidates from notebook 2 output
- Table: `dev.t4_aa_items_mapping.product_matching_candidates`
- Contains retrieved + reranked candidates (top-10 per item)

### **3. MLflow Integration** ✅
```python
Line 103-107: MLflow experiment setup
- Experiment: /Users/nimantha.hewage@lotuss.com/product_matching_retrieval
- ID: 670088752985661
- Type: MLFLOW_EXPERIMENT (GenAI Development)
```

### **4. Output Tables** ✅
```python
- LLM matches: OUTPUT_TABLES['llm_matches']
- Inference logs: OUTPUT_TABLES['inference_log']
```

---

## Workflow Dependencies

### **Prerequisites (Must run first):**

1. **Notebook 0: Configuration** ✅
   - Defines OUTPUT_TABLES, ENDPOINTS_CONFIG
   - Sets up guardrails
   - Configures AI Gateway

2. **Notebook 2: Vector Search Retrieval** ✅
   - Creates `OUTPUT_TABLES['candidates']` table
   - Provides top-10 candidates per source item

### **This Notebook (3) Will:**

1. Load candidates from notebook 2
2. Group by source item
3. Send to LLM via AI Gateway
4. Apply guardrails (PII, token limits)
5. Log to MLflow (model comparison experiments)
6. Save matches to `OUTPUT_TABLES['llm_matches']`
7. Log all requests to `OUTPUT_TABLES['inference_log']`

---

## MLflow Experiment Tracking

### **What Gets Logged:**

**Parameters:**
- LLM model (Claude Haiku, Sonnet, Llama)
- Temperature, max_tokens, top_p
- Guardrails configuration
- Data sources

**Metrics:**
- Success rate, confidence scores
- Latency (avg, median, min, max)
- Cost per item, total tokens
- Parse failures, errors, guardrail blocks

**Tags:**
- stage: testing/production
- model_provider: claude_haiku/claude_sonnet/llama_3_3
- guardrails: enabled
- data_source: makro_lotuss

---

## How to Run

### **Option 1: Databricks UI**

1. Navigate to: `/Workspace/AI Factory/match_freshfood/product-matching-pipeline/3-llm-matching-with-gateway`
2. Attach to cluster: `0108-044617-xq1bf9gr`
3. Run all cells (or specific sections)
4. Check MLflow run: Machine Learning > Experiments > product_matching_retrieval

### **Option 2: Databricks CLI**

```bash
# Run with default endpoint (Claude Haiku)
databricks notebooks run \
  --notebook-path "/Workspace/AI Factory/match_freshfood/product-matching-pipeline/3-llm-matching-with-gateway" \
  --cluster-id 0108-044617-xq1bf9gr

# Run with specific endpoint
databricks notebooks run \
  --notebook-path "/Workspace/AI Factory/match_freshfood/product-matching-pipeline/3-llm-matching-with-gateway" \
  --cluster-id 0108-044617-xq1bf9gr \
  --params '{"DEFAULT_ENDPOINT": "claude_sonnet"}'
```

---

## Testing Recommendations

### **1. Start Small (Already configured)**

The notebook is set to process **10 items** for testing:
```python
test_items = df_items_with_candidates.limit(10).collect()
```

### **2. Monitor MLflow Run**

After running, check:
```bash
# View experiment runs
databricks experiments search-runs \
  --json '{"experiment_ids": ["670088752985661"]}' \
  --output json | jq '.[] | {
    run_id: .info.run_id,
    model: .data.params.llm_model,
    success_rate: .data.metrics.success_rate_percent,
    cost: .data.metrics.total_cost_usd
  }'
```

### **3. Verify Outputs**

```sql
-- Check LLM matches
SELECT * FROM dev.t4_aa_items_mapping.llm_matches
LIMIT 10;

-- Check inference logs
SELECT 
  endpoint_name,
  source_item_name,
  matched_product_id,
  match_confidence,
  execution_time_ms,
  estimated_cost_usd
FROM dev.t4_aa_items_mapping.ai_gateway_inference_log
ORDER BY timestamp_ms DESC
LIMIT 10;
```

### **4. Compare Models**

Run experiments with different endpoints:
- `DEFAULT_ENDPOINT = "claude_haiku"` → Fast, cheap
- `DEFAULT_ENDPOINT = "claude_sonnet"` → High quality, expensive
- `DEFAULT_ENDPOINT = "llama_3_3"` → Ultra-cheap, lower quality

Compare in MLflow UI to find best cost/performance tradeoff.

---

## Compatibility Matrix

| Component | Status | Notes |
|-----------|--------|-------|
| Config import (`%run ./0-setup-and-config`) | ✅ Compatible | Line 31 |
| Candidate table read | ✅ Compatible | Line 122, uses OUTPUT_TABLES |
| AI Gateway integration | ✅ Compatible | Uses ENDPOINTS_CONFIG |
| Guardrails | ✅ Compatible | validate_guardrails() from config |
| Inference logging | ✅ Compatible | log_inference_request() from config |
| Output tables | ✅ Compatible | Uses OUTPUT_TABLES dictionary |
| MLflow experiment | ✅ Compatible | Uses existing experiment |

---

## Key Changes from Original

### **Added:**
- MLflow experiment setup (section 1.1)
- MLflow run start with parameter logging
- Metrics collection during processing (latencies, confidences, errors)
- Quality metrics calculation (success rate, parse failures, etc.)
- Cost metrics logging (total cost, tokens, per-item cost)
- Tags for run organization
- MLflow run end with summary

### **Unchanged:**
- All original functionality
- AI Gateway integration
- Guardrails logic
- Prompt templates
- Result parsing
- Output table structure
- Inference logging (24-field schema)

---

## Production Readiness

### **For Production Run:**

1. **Increase batch size:**
   ```python
   # Change from:
   test_items = df_items_with_candidates.limit(10).collect()
   
   # To (full dataset):
   test_items = df_items_with_candidates.collect()
   ```

2. **Update MLflow tags:**
   ```python
   mlflow.set_tags({
       "stage": "production",  # Changed from "testing"
       "model_provider": ENDPOINT_KEY,
       "guardrails": "enabled",
       "data_source": "makro_lotuss"
   })
   ```

3. **Set up monitoring:**
   - Alert on success_rate < 80%
   - Alert on cost > budget threshold
   - Alert on high error_rate

---

## Troubleshooting

### **If MLflow run fails:**
```python
# Check experiment exists
databricks experiments get-by-name "/Users/nimantha.hewage@lotuss.com/product_matching_retrieval"

# Verify you have permissions
# Should show your email as owner
```

### **If candidates table not found:**
```sql
-- Verify table exists
DESCRIBE TABLE dev.t4_aa_items_mapping.product_matching_candidates;

-- Check row count
SELECT COUNT(*) FROM dev.t4_aa_items_mapping.product_matching_candidates;
```

### **If AI Gateway fails:**
```python
# Test endpoint
from databricks_genai_inference import ChatCompletion

client = ChatCompletion()
response = client.predict(
    endpoint="claude_haiku_4_5",
    inputs={"messages": [{"role": "user", "content": "test"}]}
)
print(response)
```

---

## Success Criteria

After running the notebook, you should see:

✅ MLflow run appears in experiment with run ID
✅ All parameters logged (model, temperature, etc.)
✅ Metrics logged (success_rate, cost, latency, confidence)
✅ Tags applied (stage, provider, guardrails)
✅ LLM matches saved to output table
✅ Inference logs populated with 24-field schema
✅ No errors in notebook execution

---

## Next Steps

1. **Test with 10 items** (current configuration)
2. **Review MLflow run** in UI
3. **Verify output tables** populated correctly
4. **Compare different models** (Claude vs Llama)
5. **Scale to full dataset** when ready

The notebook is now ready for testing with full MLflow experiment tracking! 🚀
