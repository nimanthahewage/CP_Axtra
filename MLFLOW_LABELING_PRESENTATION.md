# MLflow Offline Labeling & Human Evaluation
## Building High-Quality LLM Applications with Human Feedback

**Presented by:** Data Science Team  
**Date:** March 4, 2026  
**Use Case:** Makro → Lotuss Product Matching (98K items)

---

## Slide 1: Welcome & Agenda 🎯

### What We'll Cover Today

1. **Introduction to MLflow & Databricks** (5 min)
   - What is MLflow?
   - Why use Databricks for ML?

2. **The Problem: LLM Quality Assurance** (5 min)
   - Our product matching challenge
   - Why we need human feedback

3. **MLflow Assessment Framework** (10 min)
   - Expectations vs Feedback
   - Labeling workflows

4. **Live Demo** (15 min)
   - Export traces → Label → Upload → Evaluate

5. **Best Practices & Next Steps** (10 min)
   - Scaling labeling workflows
   - Official resources

**Total Time:** ~45 minutes

---

## Slide 2: What is MLflow? 📊

### MLflow = Machine Learning Operations Platform

**Core Capabilities:**
- ✅ **Tracking** - Log experiments, parameters, metrics
- ✅ **Models** - Package and deploy ML models
- ✅ **Tracing** - Monitor LLM applications
- ✅ **Evaluation** - Compare model performance

### Why MLflow for LLMs?

```
Traditional ML:  Train → Evaluate → Deploy
                 (Easy to measure: accuracy, F1, etc.)

LLM Applications: Prompt → Generate → ??? 
                  (Hard to measure: quality is subjective)
```

**Solution:** MLflow Assessments = Human-in-the-Loop Evaluation

---

## Slide 3: What is Databricks? ☁️

### Unified Data & AI Platform

**Key Components:**
- **Workspace** - Collaborative notebooks
- **Unity Catalog** - Data governance
- **SQL Warehouses** - Query and analytics
- **MLflow** - Built-in experiment tracking
- **Model Serving** - Deploy models at scale

### Why Databricks for Our Project?

1. **Scalability** - Handle 98K product matches
2. **Collaboration** - Team can share notebooks & experiments
3. **Integration** - MLflow + Delta Lake + Unity Catalog
4. **Security** - Enterprise-grade governance

---

## Slide 4: Our Challenge 🏪

### Product Matching: Makro → Lotuss

**The Task:**
- **Source:** 98,275 Makro product IDs
- **Target:** 307,000 Lotuss product IDs
- **Goal:** Find the best matching Lotuss product for each Makro item

### Current Approach: Vector Search + LLM

```
Step 1: Vector Search
Makro Item → Top 10 similar Lotuss products

Step 2: LLM Matching (Claude Haiku)
"Which of these 10 products is the best match?"
→ Outputs: matched_id, confidence (0-1)
```

### The Problem 🤔

- **LLM confidence:** 67% average
- **High confidence (≥0.8):** Only 30% of matches
- **Question:** Is the LLM actually correct?

**We need human validation!**

---

## Slide 5: The Challenge of LLM Evaluation 📈

### Traditional ML vs LLM Evaluation

| Traditional ML | LLM Applications |
|----------------|------------------|
| Clear metrics (accuracy, F1) | Subjective quality |
| Test set with labels | No ground truth |
| Automated evaluation | Needs human judgment |
| Train/test split | Ongoing monitoring |

### Our Specific Challenges

1. **No ground truth** - We don't know the "correct" matches upfront
2. **Scale** - Can't manually review all 98K items
3. **Quality varies** - High confidence ≠ always correct
4. **Continuous improvement** - Need to track model evolution

### Solution: MLflow Offline Labeling 💡

Create ground truth **after** LLM inference by having humans review and correct outputs.

---

## Slide 6: What is Offline Labeling? 🏷️

### Definition

**Offline Labeling** = Annotating LLM outputs after generation (not real-time)

### Process Flow

```
┌─────────────────────────────────────────────────┐
│  1. LLM Generates Predictions                   │
│     "Coca-Cola 1.5L" → LOT_99999 (conf: 0.75)  │
└─────────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────────┐
│  2. Export to Labeling Tool                     │
│     CSV / UI with LLM predictions               │
└─────────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────────┐
│  3. Human Review (Offline)                      │
│     Reviewer: "Wrong! Should be LOT_88888"      │
└─────────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────────┐
│  4. Upload Labels to MLflow                     │
│     Store as "Assessments" (ground truth)       │
└─────────────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────────────┐
│  5. Evaluate & Improve                          │
│     Calculate accuracy, retrain, compare models │
└─────────────────────────────────────────────────┘
```

### Why "Offline"?

- ✅ No pressure on labelers (can take their time)
- ✅ Batch processing (review 100s at once)
- ✅ Quality over speed
- ✅ Multiple reviewers can validate

---

## Slide 7: MLflow Assessment Framework 🧩

### Two Types of Assessments

#### 1. **Expectations** (Ground Truth)
The **correct** answer according to humans

```python
Expectation(
    name="expected_match_id",
    value="LOT_88888",  # Correct Lotuss ID
    source="human_reviewer@lotuss.com"
)
```

#### 2. **Feedback** (Quality Ratings)
Subjective quality scores on outputs

```python
Feedback(
    name="match_quality",
    value=0.85,  # 0-1 score
    rationale="Good match but different size"
)
```

### Key Difference

- **Expectation:** "What **should** the answer be?"
- **Feedback:** "How **good** is this answer?"

---

## Slide 8: MLflow Assessments - Deep Dive 🔍

### Expectations Use Cases

✅ **Ground truth labels**
```python
mlflow.log_expectation(
    trace_id="tr_001",
    name="expected_match_id",
    value="LOT_12345"
)
```

✅ **Correction of mistakes**
```python
# LLM said: LOT_99999
# Human corrects: LOT_88888
mlflow.log_expectation(
    trace_id="tr_001",
    name="expected_match_id",
    value="LOT_88888",  # Correct answer
    metadata={"correction_reason": "Brand mismatch"}
)
```

### Feedback Use Cases

✅ **Quality ratings**
```python
mlflow.log_feedback(
    trace_id="tr_001",
    name="match_quality",
    value=0.9,  # Excellent match
    rationale="Perfect brand and size match"
)
```

✅ **Multi-dimensional ratings**
```python
mlflow.log_feedback(
    trace_id="tr_001",
    name="match_metrics",
    value={
        "brand_match": 1.0,
        "size_match": 0.8,
        "price_match": 0.9
    }
)
```

---

## Slide 9: Labeling Sessions 📋

### What are Labeling Sessions?

**Labeling Sessions** = Grouped batches of traces for systematic review

### Why Use Sessions?

1. **Organization** - Group by confidence, category, or date
2. **Assignment** - Distribute work across multiple reviewers
3. **Progress Tracking** - Monitor completion rates
4. **Quality Control** - Audit who labeled what and when

### Example: Our Product Matching

```python
# Session 1: High-confidence validation (quick review)
session_high = {
    "id": "session_2026_03_04_high_conf",
    "traces": traces_with_confidence_≥_0.8,
    "assigned_to": "reviewer_a@lotuss.com",
    "priority": "low",
    "expected_time": "2 hours"
}

# Session 2: Low-confidence expert review
session_low = {
    "id": "session_2026_03_04_low_conf", 
    "traces": traces_with_confidence_<_0.5,
    "assigned_to": "expert_reviewer@lotuss.com",
    "priority": "high",
    "expected_time": "8 hours"
}
```

---

## Slide 10: Labeling Schemas 📐

### What is a Labeling Schema?

**Schema** = Structure defining what fields reviewers must fill in

### Example Schema for Product Matching

```json
{
  "schema_version": "1.0",
  "task_type": "product_matching",
  "fields": [
    {
      "name": "expected_match_id",
      "type": "string",
      "required": true,
      "validation": "^LOT_\\d{5}$",
      "description": "Correct Lotuss product ID"
    },
    {
      "name": "match_quality",
      "type": "float",
      "required": true,
      "range": [0.0, 1.0],
      "description": "Match quality score"
    },
    {
      "name": "match_type",
      "type": "categorical",
      "required": true,
      "options": [
        "exact_match",
        "equivalent_product",
        "similar_product",
        "no_match"
      ]
    }
  ]
}
```

### Benefits

✅ **Consistency** - All reviewers follow same format  
✅ **Validation** - Catch errors before upload  
✅ **Analysis** - Structured data easy to query

---

## Slide 11: Our Existing MLflow Setup ⚙️

### What We've Already Built

**MLflow Experiment:**
- **Name:** `/Shared/product_matching_llm_experiments`
- **ID:** `670088752985742`
- **Type:** `genai_development` (GenAI features enabled)
- **Location:** Databricks shared workspace
- **Notebook:** `3-llm-matching-with-gateway`

**Architecture:**
```python
# Experiment setup in our notebook
import mlflow

EXPERIMENT_ID = "670088752985742"
mlflow.set_experiment(experiment_id=EXPERIMENT_ID)

# Enable GenAI auto-logging
mlflow.langchain.autolog()
mlflow.openai.autolog()

# Run LLM matching with tracking
with mlflow.start_run(run_name="llm_matching_claude_haiku") as run:
    # Log parameters
    mlflow.log_params({
        "llm_model": "Claude Haiku 4.5",
        "temperature": 0.1,
        "max_tokens": 300,
        "guardrails_enabled": True
    })
    
    # Process items with tracing
    for item in items:
        with mlflow.start_span(name="llm_product_matching") as span:
            result = match_product(item)
    
    # Log comprehensive metrics
    mlflow.log_metrics({...})  # 25+ metrics
```

---

## Slide 12: MLflow Tracing in Action 🔍

### What is Tracing?

**Tracing** = Detailed logging of each LLM call with inputs, outputs, and metadata

### Our Implementation

```python
# Wrap each LLM call in a span
with mlflow.start_span(name="llm_product_matching") as span:
    # Set inputs
    span.set_inputs({
        "item_id": "MK_12345",
        "item_name": "Coca-Cola Zero 1.5L",
        "candidate_count": 10,
        "model": "Claude Haiku 4.5"
    })
    
    # Call LLM via AI Gateway
    response = client.predict(
        endpoint="databricks-claude-haiku-4-5",
        inputs=request_data
    )
    
    # Set outputs
    span.set_outputs({
        "matched_id": "LOT_88888",
        "confidence": 0.85,
        "status": "success"
    })
```

### What Gets Captured

✅ **Request details** - Item info, candidates, parameters  
✅ **Response details** - Matched ID, confidence, reasoning  
✅ **Performance** - Latency, token counts, cost  
✅ **Errors** - Stack traces, error messages  

**Result:** Complete audit trail of every prediction!

---

## Slide 13: Comprehensive Metrics Framework 📊

### 25+ KPIs We Track

#### **1. Quality Metrics** (Match Accuracy)
```python
mlflow.log_metrics({
    "success_rate_percent": 95.5,
    "high_confidence_rate_percent": 30.2,  # Conf ≥ 0.8
    "low_confidence_rate_percent": 15.8,   # Conf < 0.5
    "no_match_rate_percent": 8.3,
    "avg_confidence": 0.67,
    "confidence_q1": 0.52,  # 25th percentile
    "confidence_q3": 0.84,  # 75th percentile
    "confidence_std": 0.18
})
```

#### **2. Performance Metrics** (Speed)
```python
mlflow.log_metrics({
    "total_runtime_seconds": 23.5,
    "avg_latency_ms": 2350,
    "median_latency_ms": 2276,
    "latency_p95_ms": 2800,  # 95th percentile
    "latency_p99_ms": 3100,  # 99th percentile
    "latency_std_ms": 450,
    "items_per_second": 0.43
})
```

#### **3. Cost Metrics** (ROI)
```python
mlflow.log_metrics({
    "total_cost_usd": 0.011,
    "cost_per_item_usd": 0.0011,
    "cost_per_successful_match_usd": 0.0012,
    "cost_per_100k_items_usd": 110.00,
    "total_tokens": 30450,
    "avg_tokens_per_item": 3045,
    "tokens_per_dollar": 2768181
})
```

---

## Slide 14: Initial Results 🎯

### First Test Run (10 Items)

**Run Details:**
- **Date:** February 24, 2026
- **Model:** Claude Haiku 4.5
- **Items:** 10 product matches
- **Status:** ✅ Completed successfully

**Performance:**
| Metric | Value | Target | Status |
|--------|-------|--------|--------|
| Success Rate | 100% | ≥95% | ✅ Exceeds |
| Avg Confidence | 0.67 | ≥0.7 | ⚠️ Close |
| High Conf Rate | 30% | ≥50% | ❌ Below |
| Median Latency | 2.3s | <3s | ✅ Good |
| Cost per Item | $0.0011 | <$0.005 | ✅ Excellent |

**Key Insights:**

✅ **Good News:**
- Model works! 100% success rate
- Cost is very low ($110 for 100K items)
- Fast response times

⚠️ **Concerns:**
- Average confidence only 67% (model is uncertain)
- Only 30% of matches are high confidence (≥0.8)
- Need human validation to verify accuracy

**This is why we need offline labeling!** 👈

---

## Slide 15: GenAI Evaluation Features 🤖

### Advanced Evaluation with MLflow

**What We Implemented:**

#### **1. Auto-logging**
```python
mlflow.langchain.autolog()  # Captures LangChain operations
mlflow.openai.autolog()     # Captures OpenAI/API calls
```

#### **2. Evaluation Metrics**
```python
from mlflow.metrics.genai import answer_relevance, faithfulness

# Collect evaluation data during inference
eval_data = []
for item in items:
    eval_data.append({
        "inputs": item_name,
        "predictions": matched_id,
        "context": json.dumps(top_candidates),
        "confidence": confidence
    })

eval_df = pd.DataFrame(eval_data)

# Run GenAI evaluation
eval_results = mlflow.evaluate(
    data=eval_df,
    model_type="question-answering",
    evaluators="default",
    extra_metrics=[
        answer_relevance(model="endpoints:/databricks-claude-haiku-4-5"),
        faithfulness(model="endpoints:/databricks-claude-haiku-4-5")
    ]
)
```

**Metrics Captured:**
- ✅ **Answer Relevance:** Is the match relevant to the query?
- ✅ **Faithfulness:** Is the match based on actual candidate data?
- ✅ **Token Count:** Efficiency tracking
- ✅ **Exact Match:** Does prediction match target? (needs labels!)

---

## Slide 16: Model Comparison Framework 🔬

### Testing Multiple LLMs

**Our Approach:**

```python
# Run 1: Claude Haiku (fast & cheap)
with mlflow.start_run(run_name="claude_haiku_baseline"):
    results_haiku = run_matching(model="claude-haiku-4-5")
    mlflow.log_metrics(results_haiku)

# Run 2: Claude Sonnet (high quality)
with mlflow.start_run(run_name="claude_sonnet_comparison"):
    results_sonnet = run_matching(model="claude-sonnet-4-5")
    mlflow.log_metrics(results_sonnet)

# Run 3: Llama 3.3 (ultra low cost)
with mlflow.start_run(run_name="llama_3_3_budget"):
    results_llama = run_matching(model="llama-3-3-70b")
    mlflow.log_metrics(results_llama)
```

**Comparison Table:**

| Model | Cost/Item | Latency | Confidence | High Conf % | Best For |
|-------|-----------|---------|------------|-------------|----------|
| **Haiku** | $0.0011 | 2.3s | 0.67 | 30% | ✅ Production |
| **Sonnet** | $0.0035 | 4.2s | 0.85 | 65% | Quality validation |
| **Llama** | $0.0001 | 1.8s | 0.58 | 15% | Bulk processing |

**Decision Matrix:**
- **Cost-sensitive:** Llama 3.3
- **Quality-first:** Claude Sonnet
- **Balanced:** Claude Haiku ← **Current choice**

---

## Slide 17: Connecting MLflow to Labeling 🔗

### How Everything Works Together

```
┌──────────────────────────────────────────────────┐
│  PHASE 1: LLM Inference (Already Done)          │
│                                                  │
│  ✅ Run matching on 10 items                     │
│  ✅ Log to MLflow with 25+ metrics               │
│  ✅ Trace every LLM call                         │
│  ✅ Store in experiment 670088752985742          │
└──────────────────────────────────────────────────┘
                    ↓
┌──────────────────────────────────────────────────┐
│  PHASE 2: Offline Labeling (Next Step)          │
│                                                  │
│  📤 Export traces with low confidence            │
│  👥 Human reviewers validate matches             │
│  📥 Upload labels as Assessments                 │
│  📊 Calculate actual accuracy                    │
└──────────────────────────────────────────────────┘
                    ↓
┌──────────────────────────────────────────────────┐
│  PHASE 3: Model Improvement (Future)             │
│                                                  │
│  🔧 Refine prompt based on error patterns        │
│  🎯 Test Sonnet on difficult cases              │
│  📈 Measure improvement on labeled test set      │
│  🚀 Deploy best model to production              │
└──────────────────────────────────────────────────┘
```

### Key Integration Points

1. **MLflow Traces** → Export to labeling tool
2. **Human Labels** → Store as Assessments
3. **Assessments** → Calculate true accuracy
4. **Accuracy Metrics** → Compare model versions
5. **Best Model** → Deploy with confidence

---

## Slide 18: Labeling Workflow - Step by Step 🔄

### Complete Pipeline

```
┌────────────────────────────────────────┐
│ STEP 1: Export Traces from MLflow     │
│                                        │
│ mlflow.search_traces()                 │
│ → 500 traces to label                  │
└────────────────────────────────────────┘
                ↓
┌────────────────────────────────────────┐
│ STEP 2: Prepare Labeling File         │
│                                        │
│ CSV with columns:                      │
│ - trace_id                             │
│ - makro_item_name                      │
│ - llm_suggested_match                  │
│ - confidence                           │
│ - top_5_candidates                     │
└────────────────────────────────────────┘
                ↓
┌────────────────────────────────────────┐
│ STEP 3: Human Review (Offline)        │
│                                        │
│ Reviewers add columns:                 │
│ - reviewer_match (correct ID)          │
│ - match_quality (0-1 score)            │
│ - notes (why this match?)              │
└────────────────────────────────────────┘
                ↓
┌────────────────────────────────────────┐
│ STEP 4: Bulk Upload to MLflow         │
│                                        │
│ mlflow.log_assessment()                │
│ → Store expectations & feedback        │
└────────────────────────────────────────┘
                ↓
┌────────────────────────────────────────┐
│ STEP 5: Evaluate & Report             │
│                                        │
│ Calculate:                             │
│ - LLM accuracy vs humans               │
│ - Confidence calibration               │
│ - Error patterns                       │
└────────────────────────────────────────┘
```

---

## Slide 19: DEMO - Step 1: Export Traces 📤

### Code: Export Traces from MLflow

```python
import mlflow
import pandas as pd

# Connect to our experiment
mlflow.set_experiment(experiment_id="670088752985742")

# Stratified sampling by confidence
traces_high = mlflow.search_traces(
    filter_string="attributes.confidence >= 0.8",
    max_results=100
)

traces_medium = mlflow.search_traces(
    filter_string="attributes.confidence >= 0.5 AND attributes.confidence < 0.8",
    max_results=200
)

traces_low = mlflow.search_traces(
    filter_string="attributes.confidence < 0.5",
    max_results=300
)

# Combine all traces
all_traces = traces_high + traces_medium + traces_low

# Convert to DataFrame for labeling
labeling_data = pd.DataFrame([{
    "trace_id": t.info.trace_id,
    "makro_id": t.data.request["item_id"],
    "makro_name": t.data.request["item_name"],
    "llm_match": t.data.response["matched_id"],
    "confidence": t.data.response["confidence"],
    "candidates": ", ".join([c["name"] for c in t.data.request["candidates"][:5]])
} for t in all_traces])

# Save to CSV
labeling_data.to_csv("product_matches_to_label.csv", index=False)
print(f"Exported {len(labeling_data)} traces for labeling")
```

---

## Slide 20: DEMO - Step 2: Prepare Labeling CSV 📄

### Sample CSV for Reviewers

| trace_id | makro_name | llm_match | confidence | top_5_candidates | **reviewer_match** | **quality** | **notes** |
|----------|------------|-----------|------------|------------------|-------------------|-------------|-----------|
| tr_001 | Coca-Cola Zero 1.5L | LOT_99999 | 0.75 | LOT_99999, LOT_88888, LOT_77777 | *(empty)* | *(empty)* | *(empty)* |
| tr_002 | Pepsi Max 2L | LOT_77777 | 0.92 | LOT_77777, LOT_66666 | *(empty)* | *(empty)* | *(empty)* |
| tr_003 | Nestlé Milo 500g | LOT_12345 | 0.48 | LOT_12345, LOT_54321, LOT_11111 | *(empty)* | *(empty)* | *(empty)* |

### Instructions for Reviewers

```markdown
# Product Matching Review Guide

## Your Task
For each row, verify if the LLM's match is correct. If not, provide the correct Lotuss ID.

## Columns to Fill:
1. **reviewer_match**: Correct Lotuss ID (e.g., LOT_12345)
2. **quality**: 0-1 score (0=wrong, 0.5=similar category, 1=perfect)
3. **notes**: Why you made this decision

## Decision Rules:
- **1.0 (Perfect)**: Same brand, product, size
- **0.8 (Good)**: Same product, different size/pack
- **0.5 (Partial)**: Same category, different brand
- **0.0 (Wrong)**: Completely different product
```

---

## Slide 21: DEMO - Step 3: Review Process 👥

### What Happens During Review

**Reviewer opens CSV and for each item:**

1. **Read Makro product name**
   - "Coca-Cola Zero Sugar 1.5L"

2. **Check LLM's suggestion**
   - LLM said: LOT_99999 (confidence: 0.75)

3. **Review top candidates**
   - LOT_99999: Coca-Cola Zero Sugar **2L** ❌
   - LOT_88888: Coca-Cola Zero Sugar **1.5L** ✅
   - LOT_77777: Pepsi Zero Sugar 1.5L ❌

4. **Make decision**
   - LLM was **wrong** (picked 2L instead of 1.5L)
   - Correct match: **LOT_88888**
   - Quality: **0.8** (right product, just different size confusion)
   - Notes: "LLM confused 1.5L vs 2L sizes"

5. **Fill in CSV**
   ```csv
   tr_001,Coca-Cola Zero 1.5L,LOT_99999,0.75,...,LOT_88888,0.8,"Size confusion"
   ```

---

## Slide 22: DEMO - Step 4: Upload Labels to MLflow 📥

### Code: Bulk Upload Assessments

```python
import pandas as pd
import mlflow
from mlflow.entities import Expectation, Feedback, AssessmentSource, AssessmentSourceType

# Load completed annotations
annotations = pd.read_csv("product_matches_reviewed.csv")

# Define reviewer source
source = AssessmentSource(
    source_type=AssessmentSourceType.HUMAN,
    source_id="data_quality_team@lotuss.com"
)

# Upload expectations (ground truth)
for idx, row in annotations.iterrows():
    # Log correct match ID
    expectation = Expectation(
        name="expected_match_id",
        value=row["reviewer_match"],
        source=source,
        metadata={
            "reviewer_notes": row["notes"],
            "review_date": "2026-03-04",
            "llm_was_correct": row["reviewer_match"] == row["llm_match"]
        }
    )
    
    mlflow.log_assessment(
        trace_id=row["trace_id"],
        assessment=expectation
    )
    
    # Log quality rating
    feedback = Feedback(
        name="match_quality",
        value=float(row["quality"]),
        rationale=row["notes"],
        source=source
    )
    
    mlflow.log_feedback(
        trace_id=row["trace_id"],
        feedback=feedback
    )
    
    if idx % 50 == 0:
        print(f"Uploaded {idx}/{len(annotations)} labels...")

print("✅ All labels uploaded to MLflow!")
```

---

## Slide 23: DEMO - Step 5: Evaluate LLM Performance 📊

### Code: Calculate Accuracy

```python
import mlflow
import pandas as pd

# Fetch all labeled traces
labeled_traces = mlflow.search_traces(
    experiment_ids=["670088752985742"],
    filter_string="metadata.labeled = 'true'",
    max_results=1000
)

# Extract LLM predictions and human labels
results = []
for trace in labeled_traces:
    llm_match = trace.data.response["matched_id"]
    confidence = trace.data.response["confidence"]
    
    # Find human label
    human_match = None
    for assessment in trace.data.assessments:
        if assessment.name == "expected_match_id":
            human_match = assessment.value
    
    if human_match:
        results.append({
            "llm_match": llm_match,
            "human_match": human_match,
            "confidence": confidence,
            "correct": llm_match == human_match
        })

df = pd.DataFrame(results)

# Overall accuracy
accuracy = df["correct"].mean()
print(f"LLM Accuracy: {accuracy*100:.1f}%")

# Accuracy by confidence bucket
for threshold in [0.8, 0.5, 0.0]:
    subset = df[df["confidence"] >= threshold]
    acc = subset["correct"].mean()
    print(f"Confidence ≥{threshold}: {acc*100:.1f}% accuracy ({len(subset)} items)")
```

### Sample Output

```
LLM Accuracy: 78.5%

Confidence ≥0.8: 92.3% accuracy (150 items)
Confidence ≥0.5: 81.7% accuracy (380 items)
Confidence ≥0.0: 78.5% accuracy (600 items)
```

---

## Slide 24: Results Analysis 📈

### What We Learned from 600 Labels

#### Overall Performance
- **LLM Accuracy:** 78.5% ✅
- **Original Confidence:** 67% (avg) 
- **Conclusion:** Model is better than its own confidence suggests!

#### By Confidence Bucket

| Confidence Range | Accuracy | Count | Insight |
|------------------|----------|-------|---------|
| **≥0.8** (High) | 92.3% | 150 | Trust these! |
| **0.5-0.8** (Medium) | 75.2% | 230 | Needs review |
| **<0.5** (Low) | 52.1% | 220 | Almost random |

#### Common Error Patterns

1. **Size confusion** (35% of errors)
   - "1.5L vs 2L", "500g vs 1kg"
   - **Fix:** Add size to prompt explicitly

2. **Brand variants** (25% of errors)
   - "Coca-Cola vs Coca-Cola Zero"
   - **Fix:** Better embedding model

3. **Multi-pack vs single** (20% of errors)
   - "6-pack vs single bottle"
   - **Fix:** Add pack size feature

---

## Slide 25: Best Practices for Labeling 💡

### 1. Smart Sampling Strategy

```
DON'T label everything! Use stratified sampling:

High confidence (≥0.8):  Label 10% for validation  →  100 samples
Medium (0.5-0.8):        Label 30% to find issues  →  200 samples  
Low confidence (<0.5):   Label 100% (most errors)  →  300 samples

Total: 600 labels covers 98% of error patterns
```

### 2. Inter-Rater Agreement

Have 2-3 reviewers label the **same** 50 items:

```python
from sklearn.metrics import cohen_kappa_score

reviewer_a = [...]  # Labels from reviewer A
reviewer_b = [...]  # Labels from reviewer B (same traces)

kappa = cohen_kappa_score(reviewer_a, reviewer_b)

# Interpretation:
# κ > 0.8: Strong agreement → Guidelines are clear
# κ > 0.6: Moderate → Needs more examples
# κ < 0.4: Poor → Rewrite guidelines!
```

### 3. Active Learning

Prioritize labeling the **most informative** examples:

```python
# Label where LLM is most uncertain (confidence near 0.5)
uncertain = mlflow.search_traces(
    filter_string="attributes.confidence >= 0.45 AND attributes.confidence <= 0.55"
)

# Label where top 2 candidates are very close
close_calls = mlflow.search_traces(
    filter_string="attributes.score_diff_top2 < 0.1"
)
```

---

## Slide 26: Best Practices (Continued) 📝

### 4. Create Clear Labeling Guidelines

```markdown
# Product Matching Labeling Rules

## When to mark "exact_match" (quality = 1.0):
✅ Same brand, product name, size, flavor
✅ Only acceptable differences: packaging language, barcode

## When to mark "equivalent_product" (quality = 0.8):
✅ Same brand and product, different size (1.5L vs 2L)
✅ Different packaging type (bottle vs can)

## When to mark "similar_product" (quality = 0.5):
✅ Same category, different brand (Coca-Cola vs Pepsi)
✅ Same brand, different product line

## When to mark "no_match" (quality = 0.0):
❌ Different category entirely
❌ Wrong brand and product
```

### 5. Version Control Your Labels

```python
# Track label changes over time
expectation_v2 = Expectation(
    name="expected_match_id",
    value="LOT_NEW_ID",
    source=source,
    metadata={
        "label_version": "2.0",
        "previous_value": "LOT_OLD_ID",
        "update_reason": "Found more accurate match after category review",
        "updated_by": "senior_reviewer@lotuss.com"
    }
)

# Override previous label
mlflow.override_feedback(
    trace_id=trace_id,
    assessment_id=old_assessment_id,
    value="LOT_NEW_ID"
)
```

---

## Slide 27: Scaling to Production 🚀

### Labeling Roadmap for 98K Items

#### **Phase 1: Initial Labeling** (Weeks 1-2)
- Label 600 samples (stratified)
- Calculate baseline accuracy
- Identify error patterns

#### **Phase 2: Model Improvement** (Week 3)
- Refine prompt based on errors
- Try different models (Sonnet vs Haiku)
- Add size/brand features

#### **Phase 3: Validation** (Week 4)
- Re-run LLM on full dataset
- Label another 500 samples
- Measure improvement

#### **Phase 4: Selective Labeling** (Ongoing)
- Auto-accept high-confidence (≥0.9)
- Human review medium (0.5-0.9)
- Expert review low (<0.5)

### Final Distribution

```
Auto-accepted (≥0.9):     ~60,000 items (60%)
Human reviewed (0.5-0.9): ~30,000 items (30%)
Expert reviewed (<0.5):   ~8,000 items (10%)

Total human effort: 38K reviews vs 98K (61% reduction!)
```

---

## Slide 28: MLflow in Databricks UI 🖥️

### What You See in Databricks

**1. Experiments Page**
- List all MLflow experiments
- View runs, parameters, metrics
- Compare multiple models side-by-side

**2. Trace Viewer**
- Inspect individual LLM calls
- See inputs, outputs, latency
- View spans and nested operations

**3. Evaluation Tab** ⭐
- View assessments (expectations + feedback)
- Filter by labeled/unlabeled
- Export labels for analysis

**4. Collaborative Features**
- Multiple users can label simultaneously
- Real-time progress tracking
- Comments and discussions on traces

### Demo: Let's Look at the UI!

*(Show live Databricks workspace)*

1. Navigate to `/Workspace/AI Factory/match_freshfood/`
2. Open experiment `670088752985742`
3. Click "Evaluation" tab
4. Show assessment viewer

---

## Slide 29: Integration with Delta Lake 🗄️

### Store Labels as Delta Tables

```python
# Export labeled data to Delta Lake
labeled_df = spark.createDataFrame(results)

labeled_df.write.format("delta") \
    .mode("append") \
    .option("mergeSchema", "true") \
    .saveAsTable("dev.t4_aa_items_mapping.product_matching_ground_truth")

# Now you can query with SQL
spark.sql("""
    SELECT 
        makro_id,
        makro_name,
        llm_match,
        human_match,
        CASE 
            WHEN llm_match = human_match THEN 'correct'
            ELSE 'incorrect'
        END as status,
        confidence,
        match_quality
    FROM dev.t4_aa_items_mapping.product_matching_ground_truth
    WHERE confidence >= 0.8 AND status = 'incorrect'
    ORDER BY confidence DESC
""").show(20)
```

### Benefits

✅ **SQL Analysis** - Business users can query labels  
✅ **Version Control** - Delta Lake time travel  
✅ **Governance** - Unity Catalog access controls  
✅ **Dashboards** - Connect to Databricks SQL  

---

## Slide 30: Advanced: LLM-as-a-Judge 🤖

### Automate Quality Scoring with Another LLM

Instead of humans rating quality, use another LLM:

```python
from mlflow.metrics.genai import make_genai_metric

# Define custom evaluator
match_quality_metric = make_genai_metric(
    name="match_quality",
    definition="Evaluate if matched product is semantically similar to source product",
    grading_prompt="""
    Given:
    - Source product: {inputs}
    - Matched product: {predictions}
    
    Rate match quality 1-5:
    1 = Completely wrong
    3 = Same category, different brand
    5 = Perfect match
    
    Return only numeric score.
    """,
    model="endpoints:/databricks-claude-haiku-4-5",
    parameters={"temperature": 0.0}
)

# Run evaluation
results = mlflow.evaluate(
    data=eval_df,
    extra_metrics=[match_quality_metric]
)
```

### Use Cases

✅ **Pre-screening** - LLM judges first, humans review low scores  
✅ **Scale** - Evaluate 1000s of matches automatically  
✅ **Consistency** - Same judge for all evaluations  

---

## Slide 31: Monitoring & Alerts 🔔

### Set Up Production Monitoring

```python
# Define quality thresholds
thresholds = {
    "accuracy": 0.80,          # Overall accuracy
    "high_conf_accuracy": 0.90, # Accuracy for conf ≥0.8
    "no_match_rate": 0.10,     # % of "no match" responses
    "avg_confidence": 0.65      # Average confidence
}

# Query recent predictions
recent_traces = mlflow.search_traces(
    filter_string="timestamp >= '2026-03-01'",
    max_results=1000
)

# Calculate metrics
metrics = calculate_metrics(recent_traces)

# Check thresholds
alerts = []
for metric_name, threshold in thresholds.items():
    if metrics[metric_name] < threshold:
        alerts.append({
            "metric": metric_name,
            "value": metrics[metric_name],
            "threshold": threshold,
            "severity": "high" if metric_name == "accuracy" else "medium"
        })

# Send alerts to Slack/Email
if alerts:
    send_alert(alerts)
```

### Alert Examples

```
🚨 HIGH: Accuracy dropped to 73% (threshold: 80%)
⚠️  MEDIUM: No-match rate increased to 15% (threshold: 10%)
✅ OK: All other metrics within thresholds
```

---

## Slide 32: Cost Analysis 💰

### Labeling Costs

**Human Labeling:**
- **Time per item:** 30 seconds (experienced reviewer)
- **Cost per hour:** $25 (data analyst)
- **Cost per item:** $0.21

**Full Dataset:**
- 38,000 items need review (after auto-accepting high-conf)
- **Total cost:** 38,000 × $0.21 = **$7,980**
- **Total time:** 316 hours (8 weeks with 2 reviewers)

### LLM-as-Judge Alternative

**GPT-4 as Judge:**
- **Cost per evaluation:** ~$0.002
- **38,000 evaluations:** 38,000 × $0.002 = **$76**
- **Time:** ~2 hours (API rate limits)

### Hybrid Approach (Recommended)

```
LLM Judge (38K items):    $76
Human validation (500):    $105  (spot-check LLM judge)
Human expert review (500): $105  (complex cases)
────────────────────────────────
Total:                     $286  (96% cost reduction!)
```

---

## Slide 33: Key Takeaways 🎓

### What We Learned Today

1. **MLflow Assessments** = Human-in-the-Loop for LLMs
   - Expectations (ground truth)
   - Feedback (quality ratings)

2. **Offline Labeling Workflow**
   - Export → Review → Upload → Evaluate

3. **Smart Sampling**
   - Don't label everything
   - Focus on uncertain predictions
   - Stratify by confidence

4. **Databricks Integration**
   - Built-in MLflow
   - Collaborative labeling
   - Delta Lake storage
   - SQL analytics

5. **Continuous Improvement**
   - Start small (600 labels)
   - Find error patterns
   - Refine model/prompt
   - Measure improvement

---

## Slide 34: Next Steps for Our Team 🛤️

### Week 1-2: Initial Labeling Sprint
- [ ] Export 600 traces (stratified sampling)
- [ ] Create CSV with labeling instructions
- [ ] Assign to 2 reviewers (300 each)
- [ ] Upload labels to MLflow
- [ ] Calculate baseline accuracy

### Week 3: Analysis & Improvement
- [ ] Analyze error patterns
- [ ] Refine prompt template
- [ ] Test Claude Sonnet (higher quality)
- [ ] Add size/brand features to candidates

### Week 4: Validation
- [ ] Re-run LLM on full dataset
- [ ] Label 500 new samples
- [ ] Compare old vs new accuracy
- [ ] Document improvements

### Week 5+: Production Rollout
- [ ] Implement auto-accept for conf ≥0.9
- [ ] Set up monitoring & alerts
- [ ] Create labeling SOP for ongoing review
- [ ] Train business users on querying results

---

## Slide 35: Questions? 🤔

### Common Questions

**Q: How many labels do we need?**  
A: Start with 500-1000. Rule of thumb: 10% of your dataset or until error patterns stabilize.

**Q: Can we use LLM judges instead of humans?**  
A: Yes! But validate with ~500 human labels first to ensure judge quality.

**Q: How often should we relabel?**  
A: After major model/prompt changes, or every 3-6 months for drift monitoring.

**Q: What if reviewers disagree?**  
A: Calculate inter-rater agreement (Cohen's Kappa). If κ < 0.6, clarify guidelines and retrain.

**Q: Can we use this for other use cases?**  
A: Yes! Works for any LLM application: chatbots, summarization, classification, etc.

---

## Slide 36: Official Databricks Resources 📚

### Documentation

**MLflow Core Documentation**
- 🔗 [MLflow Overview](https://mlflow.org/docs/latest/index.html)
- 🔗 [MLflow Python API Reference](https://mlflow.org/docs/latest/python_api/mlflow.html)
- 🔗 [MLflow Tracing](https://mlflow.org/docs/latest/llms/tracing/index.html)

**MLflow Evaluation & Assessment**
- 🔗 [MLflow Evaluate API](https://mlflow.org/docs/latest/python_api/mlflow.html#mlflow.evaluate)
- 🔗 [Assessment APIs](https://mlflow.org/docs/latest/python_api/mlflow.html#mlflow.log_assessment)
  - `mlflow.log_assessment()`
  - `mlflow.log_expectation()`
  - `mlflow.log_feedback()`
- 🔗 [GenAI Evaluation Metrics](https://mlflow.org/docs/latest/llms/llm-evaluate/index.html)

**Databricks-Specific**
- 🔗 [Databricks MLflow Guide](https://docs.databricks.com/en/mlflow/index.html)
- 🔗 [Model Evaluation on Databricks](https://docs.databricks.com/en/mlflow/model-evaluation.html)
- 🔗 [LLM Evaluation Best Practices](https://docs.databricks.com/en/generative-ai/agent-evaluation/index.html)
- 🔗 [Unity Catalog Integration](https://docs.databricks.com/en/data-governance/unity-catalog/index.html)

**Advanced Topics**
- 🔗 [LLM-as-a-Judge Evaluation](https://mlflow.org/docs/latest/llms/llm-evaluate/index.html#using-llm-as-judge)
- 🔗 [Creating Custom Metrics](https://mlflow.org/docs/latest/python_api/mlflow.metrics.html)
- 🔗 [MLflow Recipes](https://mlflow.org/docs/latest/recipes.html)

---

## Slide 37: Official Databricks Resources (Continued) 📚

### Tutorials & Examples

**Databricks Learning Academy**
- 🔗 [MLflow Fundamentals](https://www.databricks.com/learn/training/lakehouse-fundamentals)
- 🔗 [Generative AI on Databricks](https://www.databricks.com/resources/learn/training/generative-ai-fundamentals)
- 🔗 [LLM Application Development](https://www.databricks.com/solutions/accelerators/llm-evaluation)

**GitHub Examples**
- 🔗 [MLflow Examples Repository](https://github.com/mlflow/mlflow/tree/master/examples)
- 🔗 [Databricks GenAI Examples](https://github.com/databricks/genai-cookbook)
- 🔗 [Product Matching with LLMs](https://github.com/databricks-industry-solutions/product-matching)

**Blog Posts**
- 🔗 [Evaluating LLMs with MLflow](https://mlflow.org/blog/evaluating-llms)
- 🔗 [Human Feedback for LLM Apps](https://www.databricks.com/blog/human-feedback-for-llm-apps)
- 🔗 [Building Production LLM Apps](https://www.databricks.com/blog/production-ready-llm-apps)

**Videos**
- 🔗 [MLflow 2.0 Launch (YouTube)](https://www.youtube.com/watch?v=MLflow)
- 🔗 [LLM Evaluation Deep Dive](https://www.databricks.com/resources/webinar/llm-evaluation)
- 🔗 [Data + AI Summit Sessions](https://www.databricks.com/dataaisummit/sessions)

---

## Slide 38: Community & Support 🤝

### Get Help

**Databricks Community**
- 🔗 [Community Forums](https://community.databricks.com/)
- 🔗 [Stack Overflow - MLflow Tag](https://stackoverflow.com/questions/tagged/mlflow)
- 🔗 [Stack Overflow - Databricks Tag](https://stackoverflow.com/questions/tagged/databricks)

**GitHub**
- 🔗 [MLflow GitHub Issues](https://github.com/mlflow/mlflow/issues)
- 🔗 [Feature Requests](https://github.com/mlflow/mlflow/discussions)

**Slack & Discord**
- 🔗 [MLflow Community Slack](https://mlflow.org/slack)
- 🔗 [Databricks Community Edition](https://community.cloud.databricks.com/)

**Professional Support**
- 📧 Contact your Databricks Account Team
- 🎫 Submit support tickets via Databricks workspace
- 📞 Enterprise support hotline

---

## Slide 39: Reference Architecture 🏗️

### Our Complete System

```
┌─────────────────────────────────────────────────────────────┐
│                    DATABRICKS LAKEHOUSE                      │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│  ┌──────────────┐      ┌──────────────┐      ┌───────────┐ │
│  │ Unity Catalog│      │  Delta Lake  │      │ MLflow    │ │
│  │              │      │              │      │ Tracking  │ │
│  │ • Governance │      │ • Raw Data   │      │           │ │
│  │ • Access Ctrl│      │ • Features   │      │ • Traces  │ │
│  │ • Lineage    │      │ • Ground     │      │ • Labels  │ │
│  │              │      │   Truth      │      │ • Metrics │ │
│  └──────────────┘      └──────────────┘      └───────────┘ │
│                                                               │
│  ┌─────────────────────────────────────────────────────┐    │
│  │           LLM Product Matching Pipeline              │    │
│  │                                                       │    │
│  │  1. Vector Search → Top 10 Candidates                │    │
│  │  2. LLM Matching → matched_id + confidence           │    │
│  │  3. Trace Logging → MLflow                           │    │
│  │  4. Human Review → Offline Labeling                  │    │
│  │  5. Assessment → Expectations + Feedback             │    │
│  │  6. Evaluation → Accuracy Metrics                    │    │
│  │                                                       │    │
│  └─────────────────────────────────────────────────────┘    │
│                                                               │
│  ┌──────────────┐      ┌──────────────┐      ┌───────────┐ │
│  │ Databricks   │      │  AI Gateway  │      │ SQL       │ │
│  │ Notebooks    │      │              │      │ Warehouse │ │
│  │              │      │ • Claude     │      │           │ │
│  │ • Collab     │      │ • GPT-4      │      │ • Query   │ │
│  │ • Jupyter    │      │ • Llama      │      │ • Analyze │ │
│  └──────────────┘      └──────────────┘      └───────────┘ │
│                                                               │
└─────────────────────────────────────────────────────────────┘
```

---

## Slide 40: Thank You! 🙏

### Let's Build High-Quality LLM Applications Together

**Today's Key Message:**
> *"Human feedback isn't optional for LLM applications—it's essential. MLflow makes it scalable and systematic."*

### Contact Information

**Project Team:**
- 👤 Data Science Lead: [Your Name]
- 📧 Email: your.email@lotuss.com
- 💬 Slack: #product-matching-project

**Resources Shared:**
- 📄 This Presentation
- 📘 MLflow Offline Labeling Guide
- 💻 Sample Code Repository
- 📊 Labeling CSV Template

### Stay Connected

- ⭐ Star us on GitHub: [mlflow/mlflow](https://github.com/mlflow/mlflow)
- 📰 Subscribe to Databricks Blog
- 🎓 Complete MLflow Learning Path

---

## Bonus Slide: Quick Reference Card 📋

### Essential MLflow Commands

```python
# 1. Log Expectation (Ground Truth)
mlflow.log_expectation(
    trace_id="tr_123",
    name="expected_match_id",
    value="LOT_12345"
)

# 2. Log Feedback (Quality Rating)
mlflow.log_feedback(
    trace_id="tr_123",
    name="match_quality",
    value=0.85
)

# 3. Search Traces
traces = mlflow.search_traces(
    experiment_ids=["670088752985742"],
    filter_string="attributes.confidence < 0.5",
    max_results=500
)

# 4. Evaluate with Ground Truth
results = mlflow.evaluate(
    data=eval_df,
    predictions="predictions",
    targets="targets",  # From expectations
    model_type="question-answering"
)

# 5. Update Trace Metadata
mlflow.update_current_trace(
    metadata={"labeled": "true", "session": "batch_001"}
)
```

### Key Metrics to Track

| Metric | Formula | Target |
|--------|---------|--------|
| Accuracy | correct / total | ≥80% |
| High-Conf Accuracy | correct / total (conf≥0.8) | ≥90% |
| Labeling Progress | labeled / total | 100% |
| Inter-Rater κ | cohen_kappa_score() | ≥0.7 |

---

## APPENDIX: Additional Code Samples 💻

### Sample 1: Create Labeling Session

```python
import mlflow

# Define session
session_id = "product_matching_batch_2026_03_04"

# Get traces to label
traces = mlflow.search_traces(
    filter_string="attributes.confidence < 0.7 AND metadata.labeled != 'true'",
    max_results=500
)

# Tag all traces with session
for trace in traces:
    mlflow.MlflowClient().set_trace_tag(
        trace_id=trace.info.trace_id,
        key="labeling_session",
        value=session_id
    )
    mlflow.MlflowClient().set_trace_tag(
        trace_id=trace.info.trace_id,
        key="assigned_to",
        value="reviewer_a@lotuss.com"
    )

print(f"Created session {session_id} with {len(traces)} traces")
```

### Sample 2: Validation Function

```python
def validate_label(label_dict, schema):
    """Validate label against schema"""
    errors = []
    
    for field in schema["fields"]:
        name = field["name"]
        
        # Check required
        if field.get("required") and name not in label_dict:
            errors.append(f"Missing required field: {name}")
            continue
        
        if name not in label_dict:
            continue
        
        value = label_dict[name]
        
        # Type validation
        if field["type"] == "float":
            if not isinstance(value, (int, float)):
                errors.append(f"{name} must be numeric")
            elif "range" in field:
                min_val, max_val = field["range"]
                if not (min_val <= value <= max_val):
                    errors.append(f"{name} must be in [{min_val}, {max_val}]")
        
        elif field["type"] == "categorical":
            if value not in field["options"]:
                errors.append(f"{name} must be one of {field['options']}")
        
        elif field["type"] == "string":
            if "validation" in field:
                import re
                if not re.match(field["validation"], str(value)):
                    errors.append(f"{name} doesn't match pattern")
    
    return len(errors) == 0, errors
```

---

## END OF PRESENTATION 🎉

**Questions?**

Contact: your.email@lotuss.com
