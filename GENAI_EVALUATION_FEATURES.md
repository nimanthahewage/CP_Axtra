# MLflow GenAI Evaluation Features Implementation

## What We've Added

### ✅ **1. MLflow Tracing** (Automatic)

#### **Enabled Auto-logging:**
```python
mlflow.langchain.autolog()
mlflow.openai.autolog()
```

**What it captures automatically:**
- All LLM API calls
- Input prompts and outputs
- Token counts per call
- Latency per call
- Model parameters
- Chain of operations

#### **Manual Span Tracing:**
```python
with mlflow.start_span(name="llm_product_matching") as span:
    span.set_inputs({
        "item_id": item_id,
        "item_name": item_name,
        "candidate_count": candidate_count,
        "model": ENDPOINT_NAME,
        "temperature": 0.1
    })
    
    response = client.predict(endpoint=ENDPOINT_NAME, inputs=request_data)
    
    span.set_outputs({
        "response": response,
        "status": "success"
    })
```

**Benefits:**
- ✅ Trace every LLM call end-to-end
- ✅ Debug slow requests (which item took longest?)
- ✅ Analyze token usage per call
- ✅ Visualize traces in MLflow UI

---

### ✅ **2. MLflow GenAI Evaluation Metrics**

#### **A. Built-in Evaluators:**

```python
from mlflow.metrics.genai import answer_relevance, faithfulness

eval_results = mlflow.evaluate(
    data=eval_df,
    model_type="question-answering",
    evaluators="default",
    extra_metrics=[
        answer_relevance(model=f"endpoints:/{ENDPOINT_NAME}"),
        faithfulness(model=f"endpoints:/{ENDPOINT_NAME}")
    ],
)
```

**What gets evaluated:**
1. **Answer Relevance** - How relevant is the matched product to the source?
2. **Faithfulness** - Is the match based on actual candidate data (no hallucination)?
3. **Token Count** - Efficiency metrics
4. **Latency** - Response time

---

### ✅ **3. Enhanced Match Quality Metrics**

#### **New Metrics Added:**

**Confidence Distribution:**
- `high_confidence_rate_percent` - % of matches with confidence ≥ 0.8
- `high_confidence_count` - Count of strong matches
- `low_confidence_rate_percent` - % of matches with confidence < 0.5
- `no_match_rate_percent` - % of items with no match found
- `match_found_rate_percent` - Overall matching success rate
- `confidence_q1`, `confidence_q3`, `confidence_std` - Distribution stats

**Latency Percentiles:**
- `latency_p95_ms` - 95th percentile (SLA monitoring)
- `latency_p99_ms` - 99th percentile (outlier detection)
- `latency_std_ms` - Consistency metric

**Cost Efficiency:**
- `cost_per_successful_match_usd` - ROI metric
- `cost_per_100k_items_usd` - Scale projection
- `avg_tokens_per_item` - Token efficiency
- `tokens_per_dollar` - Cost optimization

---

## 📊 **How to Use These Features**

### **1. View Traces in MLflow UI**

**Navigate to:**
```
Machine Learning > Experiments > product_matching_llm_experiments
→ Select your run
→ Click "Traces" tab
```

**What you'll see:**
```
Trace: llm_product_matching (run 1)
├─ Input: "Coca-Cola Zero Sugar 1.5L"
├─ Candidates: 10 items
├─ LLM Call: Claude Haiku 4.5
│  ├─ Tokens: 3,045 (input: 2,850, output: 195)
│  ├─ Latency: 2,276ms
│  └─ Cost: $0.0011
├─ Output: matched_id="LOT_12345", confidence=0.85
└─ Status: success

Trace: llm_product_matching (run 2)
├─ Input: "Pepsi Max 2L"
├─ Candidates: 10 items
├─ LLM Call: Claude Haiku 4.5
│  ├─ Tokens: 2,980
│  ├─ Latency: 1,584ms
│  └─ Cost: $0.0010
├─ Output: matched_id="LOT_67890", confidence=0.92
└─ Status: success
```

**Use Cases:**
- Debug which items are slow
- Identify token-heavy prompts
- Find expensive outliers
- Analyze failure patterns

---

### **2. Run Evaluation Comparisons**

#### **Compare Models:**

```python
# Run 1: Claude Haiku
run_haiku = mlflow.start_run(run_name="claude_haiku_test")
# ... process items ...
eval_haiku = mlflow.evaluate(data=eval_df, ...)
mlflow.end_run()

# Run 2: Claude Sonnet
run_sonnet = mlflow.start_run(run_name="claude_sonnet_test")
# ... process items ...
eval_sonnet = mlflow.evaluate(data=eval_df, ...)
mlflow.end_run()

# Compare in UI: Experiments → Compare Runs
```

**Comparison Metrics:**
| Metric | Claude Haiku | Claude Sonnet | Winner |
|--------|--------------|---------------|--------|
| Success Rate | 100% | 100% | Tie |
| Avg Confidence | 0.67 | 0.85 | Sonnet |
| High Conf Rate | 30% | 65% | Sonnet |
| Cost/Item | $0.0011 | $0.0035 | Haiku |
| Latency p95 | 2.8s | 4.2s | Haiku |
| **Cost-Quality Ratio** | **0.61** | **0.24** | **Haiku** |

**Decision:** Haiku = 70% cost savings for 18% confidence drop → **Choose Haiku**

---

### **3. Monitor Production Quality**

#### **A. Set Up Alerts:**

```python
# In MLflow UI or via API
alert_rules = {
    "success_rate_percent < 95": "Critical",
    "high_confidence_rate_percent < 50": "Warning",
    "latency_p95_ms > 5000": "Warning",
    "cost_per_item_usd > 0.005": "Budget Alert",
    "no_match_rate_percent > 20": "Coverage Alert"
}
```

#### **B. Track Metrics Over Time:**

```python
# Query historical runs
runs = mlflow.search_runs(
    experiment_ids=["670088752985742"],
    order_by=["start_time DESC"],
    max_results=100
)

# Plot trends
import matplotlib.pyplot as plt
plt.plot(runs['start_time'], runs['metrics.success_rate_percent'])
plt.title('Success Rate Over Time')
plt.xlabel('Date')
plt.ylabel('Success Rate %')
```

**Detect Model Drift:**
```
Week 1: Success rate = 95%, Avg confidence = 0.85
Week 2: Success rate = 92%, Avg confidence = 0.78 ← Degrading
Week 3: Success rate = 88%, Avg confidence = 0.72 ← Action needed!
```

---

## 🎯 **Advanced GenAI Evaluation Features**

### **1. LLM-as-a-Judge Evaluation**

```python
# Custom evaluator using another LLM to judge quality
from mlflow.metrics.genai import make_genai_metric

match_quality_metric = make_genai_metric(
    name="match_quality",
    definition="Evaluate if the matched product is semantically similar to the source product.",
    grading_prompt="""
    Given:
    - Source product: {inputs}
    - Matched product: {predictions}
    - Confidence score: {confidence}
    
    Rate the match quality from 1-5:
    1 = Completely wrong match
    3 = Partially correct (same category but different product)
    5 = Perfect match
    
    Return only the numeric score.
    """,
    model=f"endpoints:/{ENDPOINT_NAME}",
    parameters={"temperature": 0.0},
    aggregations=["mean", "variance", "p90"],
    greater_is_better=True
)

eval_results = mlflow.evaluate(
    data=eval_df,
    extra_metrics=[match_quality_metric]
)
```

**Benefits:**
- Automatic quality assessment without human review
- Consistent evaluation across all runs
- Scalable to 100K+ items

---

### **2. Retrieval Evaluation**

```python
# Evaluate if the correct match was in the candidate list
from mlflow.metrics.genai import retrieval_precision_at_k

retrieval_metrics = [
    retrieval_precision_at_k(k=3),  # Was answer in top 3?
    retrieval_precision_at_k(k=5),  # Was answer in top 5?
    retrieval_precision_at_k(k=10), # Was answer in top 10?
]

eval_results = mlflow.evaluate(
    data=eval_df,
    extra_metrics=retrieval_metrics
)
```

**Insights:**
- If precision@3 is low but precision@10 is high → Retrieval ranking needs work
- If precision@10 is low → Need better embeddings or more candidates

---

### **3. Custom Business Metrics**

```python
# Define business-specific metrics
def match_accuracy(eval_df):
    """Custom metric: % of matches that are in same category"""
    # Add your business logic here
    correct_category = 0
    for idx, row in eval_df.iterrows():
        if is_same_category(row['inputs'], row['predictions']):
            correct_category += 1
    return correct_category / len(eval_df)

# Log custom metric
mlflow.log_metric("category_match_accuracy", match_accuracy(eval_df))
```

---

## 📈 **GenAI Evaluation Dashboard**

### **What You Can Track:**

**1. Model Performance:**
- Answer relevance score
- Faithfulness score
- Match quality rating (LLM-as-judge)
- Category accuracy

**2. Efficiency:**
- Tokens per item
- Cost per successful match
- Latency percentiles
- Throughput (items/sec)

**3. Quality Distribution:**
- Confidence histogram
- High/medium/low confidence rates
- No-match rate trends
- Error rate by type

**4. Business Impact:**
- Coverage (% of catalog matched)
- Cost at scale (projected for 100K items)
- ROI (quality score / cost)

---

## 🚀 **Quick Start: View Your Current Run**

### **1. Check Traces:**

```python
# Get traces for your run
import mlflow

client = mlflow.tracking.MlflowClient()
run_id = "your_run_id"

traces = client.search_traces(
    experiment_ids=["670088752985742"],
    filter_string=f"attributes.run_id = '{run_id}'"
)

# Each trace shows:
for trace in traces:
    print(f"Trace: {trace.info.request_id}")
    print(f"  Duration: {trace.info.execution_time_ms}ms")
    print(f"  Status: {trace.info.status}")
    print(f"  Inputs: {trace.data.request}")
    print(f"  Outputs: {trace.data.response}")
```

### **2. View in UI:**

Navigate to:
```
https://your-databricks-workspace.azuredatabricks.net/ml/experiments/670088752985742
→ Click on your run
→ Tabs: Overview | Metrics | Parameters | Artifacts | Traces | Evaluation
```

---

## 💡 **Best Practices**

### **DO:**
✅ Use tracing for every LLM call
✅ Log evaluation data (inputs, outputs, context)
✅ Set up custom metrics for business logic
✅ Compare runs side-by-side in MLflow UI
✅ Monitor p95/p99 latency for SLAs
✅ Track cost efficiency metrics

### **DON'T:**
❌ Skip evaluation data collection
❌ Only track average metrics (use percentiles)
❌ Ignore low-confidence matches
❌ Compare runs with different data sizes
❌ Forget to log prompt versions

---

## 📊 **Example: Full Evaluation Flow**

```python
# 1. Run experiment with tracing
with mlflow.start_run(run_name="claude_haiku_v2") as run:
    # Log parameters
    mlflow.log_params({
        "model": "Claude Haiku 4.5",
        "temperature": 0.1,
        "prompt_version": "v2_with_examples"
    })
    
    # Process items with tracing
    for item in items:
        with mlflow.start_span(name="llm_match") as span:
            result = match_product(item)
            eval_data.append(result)
    
    # Log metrics
    mlflow.log_metrics({
        "success_rate": 95.5,
        "avg_confidence": 0.78,
        "cost_per_item": 0.0011
    })
    
    # Run evaluation
    eval_df = pd.DataFrame(eval_data)
    eval_results = mlflow.evaluate(
        data=eval_df,
        model_type="question-answering",
        extra_metrics=[answer_relevance(), match_quality_metric]
    )
    
    run_id = run.info.run_id

# 2. Analyze results
print(f"Evaluation complete: {run_id}")
print(f"Answer relevance: {eval_results.metrics['answer_relevance']}")
print(f"Match quality: {eval_results.metrics['match_quality/mean']}")

# 3. Compare with baseline
comparison = mlflow.search_runs(
    experiment_ids=["670088752985742"],
    filter_string="tags.prompt_version IN ('v1_basic', 'v2_with_examples')"
)
print(comparison[['tags.prompt_version', 'metrics.answer_relevance', 'metrics.cost_per_item']])
```

---

## Summary

**Now Tracking:**
1. ✅ **Traces** - Every LLM call captured end-to-end
2. ✅ **GenAI Metrics** - Answer relevance, faithfulness
3. ✅ **Enhanced KPIs** - 15+ new metrics for quality, cost, efficiency
4. ✅ **Evaluation Framework** - Automatic quality assessment

**Next Steps:**
1. Run notebook with new features
2. View traces in MLflow UI
3. Compare Claude Haiku vs Sonnet
4. Set up production monitoring alerts
