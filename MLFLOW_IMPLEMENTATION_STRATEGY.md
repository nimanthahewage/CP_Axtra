# MLflow Implementation Strategy - Product Matching Pipeline

## Executive Summary

**You were absolutely right!** MLflow tracking belongs in the **LLM matching notebook**, not the vector search notebook.

---

## Why MLflow in LLM Matching (Notebook 3)? ✅

### **LLM Matching = ML Experimentation**

1. **Model Comparison**
   - Test different LLMs: Claude Haiku, Claude Sonnet, Llama 3.3
   - Compare performance across providers
   - Track which model gives best accuracy

2. **Hyperparameter Tuning**
   - Temperature: 0.0 → 1.0
   - Top-p: Different sampling strategies
   - Max tokens: Response length limits
   - System prompts: Instruction variations

3. **Quality Metrics**
   - Success rate (% of successful matches)
   - Confidence scores (mean, median, distribution)
   - Parse failure rate
   - Guardrail block rate

4. **Cost Optimization**
   - Cost per item across different models
   - Token usage tracking
   - Cost vs accuracy tradeoffs
   - ROI analysis

5. **Prompt Engineering**
   - A/B test different prompt templates
   - Compare structured vs unstructured outputs
   - Track prompt effectiveness

---

## Why NOT in Vector Search (Notebook 2)? ❌

### **Vector Search = Data Preprocessing/ETL**

1. **Deterministic Process**
   - Given an embedding → retrieve nearest neighbors
   - No randomness, no experimentation
   - Like tracking "SELECT * FROM table" with MLflow

2. **Infrastructure, Not ML**
   - It's a database lookup operation
   - Vector Search is managed infrastructure
   - You're not "training" or "experimenting"

3. **Performance Tracking ≠ ML Tracking**
   - Items/minute → monitor with Databricks metrics
   - Latency → monitor with system observability
   - Not ML model performance

4. **Bad Practice**
   - Clutters notebooks with unnecessary logging
   - Mixes ETL with ML experimentation
   - Makes code harder to maintain

---

## What We Implemented

### **Notebook 3: LLM Matching (3-llm-matching-with-gateway.py)**

#### **MLflow Experiment:**
```python
Experiment: /Users/nimantha.hewage@lotuss.com/product_matching_retrieval
ID: 670088752985661
Type: MLFLOW_EXPERIMENT (GenAI Development)
```

#### **Parameters Logged:**
```python
{
    # Model configuration
    "llm_endpoint": "claude_haiku_4_5",
    "llm_model": "Claude Haiku 4.5",
    "llm_provider": "Anthropic",
    "temperature": 0.3,
    "max_tokens": 1000,
    "top_p": 1.0,
    
    # Guardrails
    "guardrails_enabled": True,
    "pii_detection": True,
    "cost_control": True,
    
    # Data
    "items_to_process": 10,
    "candidate_source_table": "dev.t4_aa_items_mapping.product_matching_candidates",
    "output_table": "dev.t4_aa_items_mapping.llm_matches",
    "inference_log_table": "dev.t4_aa_items_mapping.ai_gateway_inference_log"
}
```

#### **Metrics Tracked:**
```python
# Performance Metrics
- total_items_processed
- total_runtime_seconds
- avg_latency_ms, median_latency_ms, min_latency_ms, max_latency_ms

# Quality Metrics
- success_count, success_rate_percent
- avg_confidence, median_confidence, min_confidence, max_confidence
- parse_failure_rate_percent
- error_rate_percent
- blocked_rate_percent

# Error Tracking
- guardrail_blocks
- parse_failures
- errors

# Cost Metrics
- total_cost_usd
- total_tokens
- avg_cost_per_item_usd
- cost_per_1000_items_usd
```

#### **Tags for Organization:**
```python
{
    "stage": "testing",  # or "production"
    "model_provider": "claude_haiku",
    "guardrails": "enabled",
    "data_source": "makro_lotuss"
}
```

---

## Use Cases Enabled by MLflow

### **1. Model Comparison Experiments**

```python
# Experiment 1: Claude Haiku
Run 1: temperature=0.3, success_rate=85%, cost=$0.002/item

# Experiment 2: Claude Sonnet  
Run 2: temperature=0.3, success_rate=92%, cost=$0.008/item

# Experiment 3: Llama 3.3
Run 3: temperature=0.3, success_rate=78%, cost=$0.0001/item

# Compare in MLflow UI → Choose best cost/accuracy tradeoff
```

### **2. Prompt Engineering**

```python
# Prompt v1: Simple instruction
Run 1: success_rate=80%, avg_confidence=0.75

# Prompt v2: Detailed instruction + examples
Run 2: success_rate=90%, avg_confidence=0.85

# Prompt v3: Thai language instruction
Run 3: success_rate=95%, avg_confidence=0.92
```

### **3. Hyperparameter Tuning**

```python
# Temperature scan
temperature=0.0 → success_rate=70%, confidence_std=0.05 (too deterministic)
temperature=0.3 → success_rate=85%, confidence_std=0.15 (balanced)
temperature=0.7 → success_rate=75%, confidence_std=0.25 (too random)
```

### **4. Production Monitoring**

```python
# Track model drift over time
Week 1: success_rate=90%
Week 2: success_rate=88%  ← Quality degrading?
Week 3: success_rate=85%  ← Need to retrain/adjust?
```

---

## How to Use MLflow for Experiments

### **Run Different Models:**

```bash
# Terminal 1: Test Claude Haiku
databricks notebooks run \
  --notebook-path /Workspace/AI Factory/match_freshfood/3-llm-matching-with-gateway \
  --params '{"DEFAULT_ENDPOINT": "claude_haiku"}'

# Terminal 2: Test Claude Sonnet
databricks notebooks run \
  --notebook-path /Workspace/AI Factory/match_freshfood/3-llm-matching-with-gateway \
  --params '{"DEFAULT_ENDPOINT": "claude_sonnet"}'

# Terminal 3: Test Llama 3.3
databricks notebooks run \
  --notebook-path /Workspace/AI Factory/match_freshfood/3-llm-matching-with-gateway \
  --params '{"DEFAULT_ENDPOINT": "llama_3_3"}'
```

### **Compare in MLflow UI:**

1. Navigate to: **Machine Learning > Experiments > product_matching_retrieval**
2. See all runs side-by-side
3. Compare metrics: success_rate, cost, latency, confidence
4. Sort by best performer
5. Download results as CSV

### **CLI Query:**

```bash
# Get all runs for comparison
databricks experiments search-runs \
  --json '{"experiment_ids": ["670088752985661"]}' \
  --output json | jq '.[] | {
    run_id: .info.run_id,
    model: .data.params.llm_model,
    success_rate: .data.metrics.success_rate_percent,
    cost: .data.metrics.avg_cost_per_item_usd,
    confidence: .data.metrics.avg_confidence
  }'
```

---

## Best Practices Summary

### ✅ **DO Use MLflow For:**

1. LLM model comparison (GPT-4 vs Claude vs Llama)
2. Prompt engineering experiments
3. Hyperparameter tuning (temperature, top_p)
4. Quality metrics tracking (accuracy, confidence)
5. Cost optimization analysis
6. Production monitoring (model drift)
7. A/B testing different approaches

### ❌ **DON'T Use MLflow For:**

1. ETL/data preprocessing steps
2. Vector search retrieval (deterministic lookups)
3. Database queries
4. Data cleaning operations
5. Simple data transformations
6. Infrastructure performance metrics

---

## File Structure

```
product-matching-pipeline/
├── 0-setup-and-config.py           # Configuration (no MLflow)
├── 1-clean-and-embed.py            # Data prep (no MLflow)
├── 2-retrieve-candidates-vectorsearch.py  # ETL (NO MLflow) ❌
├── 3-llm-matching-with-gateway.py  # ML experiments (YES MLflow) ✅
└── 4-evaluation.py                 # Quality metrics (YES MLflow) ✅
```

---

## Next Steps

### **Immediate:**
1. ✅ MLflow implemented in notebook 3 (LLM matching)
2. ✅ MLflow removed from notebook 2 (vector search)
3. Test runs with different models

### **Short-term:**
1. Run experiments: Claude Haiku vs Sonnet vs Llama
2. Compare results in MLflow UI
3. Choose optimal model for production

### **Long-term (Workstream 3):**
1. Implement A/B testing framework
2. Set up automated experiment tracking
3. Build MLflow dashboards for stakeholders
4. Integrate with model registry

---

## MLflow Experiment Structure

```
/Users/nimantha.hewage@lotuss.com/product_matching_retrieval/
├── Run 1: claude_haiku_20260224_1430
│   ├── Parameters: temperature=0.3, model=Claude Haiku 4.5
│   ├── Metrics: success_rate=85%, cost=$0.002/item
│   └── Tags: stage=testing, provider=anthropic
├── Run 2: claude_sonnet_20260224_1500
│   ├── Parameters: temperature=0.3, model=Claude Sonnet 4.5
│   ├── Metrics: success_rate=92%, cost=$0.008/item
│   └── Tags: stage=testing, provider=anthropic
└── Run 3: llama_3_3_20260224_1530
    ├── Parameters: temperature=0.3, model=Llama 3.3 70B
    ├── Metrics: success_rate=78%, cost=$0.0001/item
    └── Tags: stage=testing, provider=databricks
```

---

## Conclusion

**Your instinct was 100% correct:**

- ✅ **LLM matching = ML experimentation** → MLflow makes perfect sense
- ❌ **Vector search = ETL/infrastructure** → MLflow is overkill and bad practice

The implementation now reflects this properly:
- Notebook 2: Clean vector search retrieval without MLflow clutter
- Notebook 3: Full MLflow experiment tracking for LLM comparison

This follows industry best practices and makes the codebase maintainable and clear.
