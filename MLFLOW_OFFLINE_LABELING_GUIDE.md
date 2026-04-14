# MLflow Offline Labeling & Evaluation Guide for Product Matching

## Overview

MLflow provides **offline labeling capabilities** through its Evaluation and Assessment features. This allows you to:
- Collect human feedback on LLM outputs offline
- Create labeled datasets for model evaluation
- Track ground truth annotations systematically
- Compare LLM predictions against human labels

## 🎯 What is Offline Labeling?

**Offline labeling** means annotating your LLM outputs **after they've been generated**, typically by human reviewers. This is different from online evaluation where metrics are computed automatically during inference.

### Your Product Matching Use Case

For your **98,275 Makro → Lotuss product matching task**:
1. LLM generates product matches
2. Human reviewers validate matches offline
3. Corrections are logged as "assessments"
4. These labels become your ground truth dataset
5. Future model improvements are measured against this labeled data

---

## 📊 MLflow Assessment Framework

### 1. **Two Types of Assessments**

#### **A. Expectations (Ground Truth)**
Labels representing the **correct/expected** outcome:

```python
import mlflow
from mlflow.entities import Expectation, AssessmentSource, AssessmentSourceType

# After LLM suggests: Makro_12345 → LOT_99999
# Human reviewer says: "Wrong! Should be LOT_88888"

source = AssessmentSource(
    source_type=AssessmentSourceType.HUMAN,
    source_id="reviewer@lotuss.com"
)

expectation = Expectation(
    name="expected_match_id",
    value="LOT_88888",  # Correct Lotuss ID
    source=source,
    metadata={
        "reviewer_confidence": "high",
        "review_date": "2026-03-04",
        "correction_reason": "Brand name mismatch in LLM output"
    }
)

mlflow.log_assessment(
    trace_id="trace_12345",
    assessment=expectation
)
```

#### **B. Feedback (Quality Ratings)**
Subjective quality scores on LLM outputs:

```python
from mlflow.entities import Feedback

# Human reviewer rates the match quality
feedback = Feedback(
    name="match_quality",
    value=0.85,  # 0-1 scale
    rationale="Correct category and brand, but different pack size",
    source=AssessmentSource(
        source_type=AssessmentSourceType.HUMAN,
        source_id="reviewer@lotuss.com"
    ),
    metadata={
        "review_time_seconds": 12,
        "is_ambiguous": False
    }
)

mlflow.log_feedback(
    trace_id="trace_12345",
    feedback=feedback
)
```

---

## 🔧 Setup: Offline Labeling Workflow

### **Step 1: Export Traces for Labeling**

```python
import mlflow
import pandas as pd

# Get all LLM matching traces from your experiment
traces = mlflow.search_traces(
    experiment_ids=["670088752985742"],
    max_results=1000,
    return_type="pandas"
)

# Extract relevant fields for reviewers
labeling_data = pd.DataFrame({
    "trace_id": traces["trace_id"],
    "makro_item_id": traces.apply(lambda row: row["request"]["item_id"], axis=1),
    "makro_item_name": traces.apply(lambda row: row["request"]["item_name"], axis=1),
    "llm_suggested_match": traces.apply(lambda row: row["response"]["matched_id"], axis=1),
    "llm_confidence": traces.apply(lambda row: row["response"]["confidence"], axis=1),
    "candidates_shown": traces.apply(lambda row: len(row["request"]["candidates"]), axis=1),
    "timestamp": traces["timestamp_ms"]
})

# Save for offline review
labeling_data.to_csv("product_matches_to_review.csv", index=False)
```

### **Step 2: Create Labeling Interface** (Simple CSV Approach)

Prepare a CSV with columns for reviewers:

```csv
trace_id,makro_item_id,makro_name,llm_match,candidates,reviewer_match,match_quality,notes
tr_001,MK_12345,"Coca-Cola 1.5L",LOT_99999,"LOT_99999, LOT_88888",LOT_88888,0.7,"Size difference"
tr_002,MK_12346,"Pepsi Max 2L",LOT_77777,"LOT_77777, LOT_66666",LOT_77777,1.0,"Perfect match"
```

**Reviewers fill in:**
- `reviewer_match`: Correct Lotuss ID
- `match_quality`: 0-1 score
- `notes`: Why they made this decision

### **Step 3: Bulk Upload Labels to MLflow**

```python
import pandas as pd
import mlflow
from mlflow.entities import Expectation, Feedback, AssessmentSource, AssessmentSourceType

# Load reviewer annotations
annotations = pd.read_csv("product_matches_reviewed.csv")

# Reviewer source info
source = AssessmentSource(
    source_type=AssessmentSourceType.HUMAN,
    source_id="data_quality_team@lotuss.com"
)

# Upload expectations (ground truth)
for idx, row in annotations.iterrows():
    # Log the correct match as expectation
    expectation = Expectation(
        name="expected_match_id",
        value=row["reviewer_match"],
        source=source,
        metadata={
            "reviewer_notes": row["notes"],
            "review_date": pd.Timestamp.now().isoformat()
        }
    )
    
    mlflow.log_assessment(
        trace_id=row["trace_id"],
        assessment=expectation
    )
    
    # Log quality rating as feedback
    feedback = Feedback(
        name="match_quality",
        value=float(row["match_quality"]),
        rationale=row["notes"],
        source=source
    )
    
    mlflow.log_feedback(
        trace_id=row["trace_id"],
        feedback=feedback
    )
    
    print(f"Logged labels for trace {row['trace_id']}")
```

---

## 📈 Advanced: Labeling Sessions

### What are Labeling Sessions?

**Labeling sessions** group related traces for systematic annotation. This is useful when:
- Multiple reviewers work on different batches
- You want to track labeling progress
- You need audit trails of who labeled what

### Use Case: Batch Product Review

```python
import mlflow

# Session 1: High-confidence matches (quick review)
session_id_1 = "session_2026_03_04_high_confidence"

high_conf_traces = mlflow.search_traces(
    experiment_ids=["670088752985742"],
    filter_string="attributes.confidence >= 0.8",
    max_results=500
)

for trace in high_conf_traces:
    # Tag traces with session ID
    mlflow.update_current_trace(
        metadata={
            "labeling_session": session_id_1,
            "assigned_reviewer": "reviewer_a@lotuss.com",
            "priority": "low"
        }
    )
```

```python
# Session 2: Low-confidence matches (expert review)
session_id_2 = "session_2026_03_04_low_confidence"

low_conf_traces = mlflow.search_traces(
    experiment_ids=["670088752985742"],
    filter_string="attributes.confidence < 0.5",
    max_results=200
)

for trace in low_conf_traces:
    mlflow.update_current_trace(
        metadata={
            "labeling_session": session_id_2,
            "assigned_reviewer": "expert_reviewer@lotuss.com",
            "priority": "high",
            "requires_category_expert": True
        }
    )
```

### Track Session Progress

```python
# Query traces by session
session_traces = mlflow.search_traces(
    experiment_ids=["670088752985742"],
    filter_string="metadata.labeling_session = 'session_2026_03_04_high_confidence'"
)

# Count how many have been labeled
labeled_count = sum(1 for t in session_traces if t.data.assessments)
total_count = len(session_traces)

print(f"Labeling Progress: {labeled_count}/{total_count} ({labeled_count/total_count*100:.1f}%)")
```

---

## 🏗️ Labeling Schemas

### What are Labeling Schemas?

**Labeling schemas** define the structure of your annotations - what fields reviewers should fill in and their valid values.

### Example Schema for Product Matching

```python
labeling_schema = {
    "schema_version": "1.0",
    "task_type": "product_matching",
    "fields": [
        {
            "name": "expected_match_id",
            "type": "string",
            "required": True,
            "description": "Correct Lotuss product ID",
            "validation": r"^LOT_\d{5}$"  # Must match LOT_XXXXX
        },
        {
            "name": "match_quality",
            "type": "float",
            "required": True,
            "range": [0.0, 1.0],
            "description": "Match quality score",
            "options": {
                "0.0": "Completely wrong",
                "0.5": "Same category, different product",
                "1.0": "Perfect match"
            }
        },
        {
            "name": "match_type",
            "type": "categorical",
            "required": True,
            "options": ["exact_match", "equivalent_product", "similar_product", "no_match"],
            "description": "Type of product match"
        },
        {
            "name": "review_confidence",
            "type": "categorical",
            "required": True,
            "options": ["low", "medium", "high"],
            "description": "Reviewer's confidence in their label"
        },
        {
            "name": "correction_reason",
            "type": "multi_select",
            "required": False,
            "options": [
                "brand_mismatch",
                "size_difference",
                "packaging_difference",
                "flavor_variant",
                "category_error",
                "duplicate_product"
            ]
        },
        {
            "name": "notes",
            "type": "text",
            "required": False,
            "max_length": 500
        }
    ]
}

# Save schema as experiment tag
import json
mlflow.set_experiment_tag(
    "labeling_schema",
    json.dumps(labeling_schema)
)
```

### Enforce Schema During Labeling

```python
def validate_label(label: dict, schema: dict):
    """Validate label against schema"""
    for field in schema["fields"]:
        field_name = field["name"]
        
        # Check required fields
        if field["required"] and field_name not in label:
            raise ValueError(f"Required field '{field_name}' missing")
        
        if field_name not in label:
            continue
        
        value = label[field_name]
        
        # Type validation
        if field["type"] == "float":
            if not isinstance(value, (int, float)):
                raise ValueError(f"{field_name} must be numeric")
            if "range" in field:
                min_val, max_val = field["range"]
                if not (min_val <= value <= max_val):
                    raise ValueError(f"{field_name} must be between {min_val} and {max_val}")
        
        elif field["type"] == "categorical":
            if value not in field["options"]:
                raise ValueError(f"{field_name} must be one of {field['options']}")
        
        elif field["type"] == "string":
            if "validation" in field:
                import re
                if not re.match(field["validation"], value):
                    raise ValueError(f"{field_name} doesn't match pattern {field['validation']}")
    
    return True

# Example usage
label = {
    "expected_match_id": "LOT_12345",
    "match_quality": 0.85,
    "match_type": "exact_match",
    "review_confidence": "high",
    "correction_reason": ["size_difference"],
    "notes": "Pack size is 1.5L vs 2L"
}

validate_label(label, labeling_schema)  # Passes validation
```

---

## 🎨 Real-World Labeling Workflow

### **Complete Pipeline: Makro → Lotuss Product Matching**

#### **Phase 1: LLM Inference** (Already Done)

Your notebook 3 generates matches and logs traces to MLflow.

#### **Phase 2: Sampling for Labeling**

```python
import mlflow

# Stratified sampling strategy
samples = {
    "high_confidence": mlflow.search_traces(
        filter_string="attributes.confidence >= 0.8",
        max_results=100  # 100 high-confidence samples
    ),
    "medium_confidence": mlflow.search_traces(
        filter_string="attributes.confidence >= 0.5 AND attributes.confidence < 0.8",
        max_results=200  # 200 medium samples
    ),
    "low_confidence": mlflow.search_traces(
        filter_string="attributes.confidence < 0.5",
        max_results=300  # 300 low-confidence samples (need more review)
    )
}

# Export to labeling tool
for category, traces in samples.items():
    df = pd.DataFrame([{
        "trace_id": t.info.trace_id,
        "makro_id": t.data.request["item_id"],
        "makro_name": t.data.request["item_name"],
        "llm_match": t.data.response["matched_id"],
        "confidence": t.data.response["confidence"],
        "category": category
    } for t in traces])
    
    df.to_csv(f"labeling_{category}.csv", index=False)
```

#### **Phase 3: Offline Labeling**

**Option A: CSV-Based (Simple)**
- Reviewers download CSVs
- Fill in labels using Excel/Google Sheets
- Upload completed CSVs

**Option B: Custom UI (Advanced)**
```python
# Streamlit labeling interface
import streamlit as st
import mlflow

st.title("Product Match Reviewer")

# Load unlabeled traces
traces = mlflow.search_traces(
    filter_string="metadata.labeled != 'true'",
    max_results=50
)

for trace in traces:
    st.subheader(f"Trace ID: {trace.info.trace_id}")
    
    # Show LLM's suggestion
    st.write(f"**Makro Item:** {trace.data.request['item_name']}")
    st.write(f"**LLM Match:** {trace.data.response['matched_id']} (Confidence: {trace.data.response['confidence']})")
    
    # Show candidates
    st.write("**Top Candidates:**")
    for candidate in trace.data.request["candidates"][:5]:
        st.write(f"- {candidate['name']} (ID: {candidate['id']})")
    
    # Labeling form
    with st.form(f"form_{trace.info.trace_id}"):
        correct_match = st.text_input("Correct Lotuss ID")
        quality = st.slider("Match Quality", 0.0, 1.0, 0.5)
        match_type = st.selectbox("Match Type", ["exact", "equivalent", "similar", "no_match"])
        notes = st.text_area("Notes")
        
        if st.form_submit_button("Submit Label"):
            # Log to MLflow
            expectation = Expectation(
                name="expected_match_id",
                value=correct_match,
                source=AssessmentSource(
                    source_type=AssessmentSourceType.HUMAN,
                    source_id=st.session_state.get("user_email", "unknown")
                ),
                metadata={
                    "match_type": match_type,
                    "notes": notes
                }
            )
            mlflow.log_assessment(trace.info.trace_id, expectation)
            
            feedback = Feedback(
                name="match_quality",
                value=quality,
                rationale=notes
            )
            mlflow.log_feedback(trace.info.trace_id, feedback)
            
            # Mark as labeled
            mlflow.update_current_trace(
                metadata={"labeled": "true"}
            )
            
            st.success("Label saved!")
```

#### **Phase 4: Quality Analysis**

```python
# Analyze labeling results
import mlflow

# Get all labeled traces
labeled_traces = mlflow.search_traces(
    filter_string="metadata.labeled = 'true'",
    max_results=1000
)

# Calculate agreement with LLM
correct_count = 0
for trace in labeled_traces:
    llm_match = trace.data.response["matched_id"]
    
    # Find human label
    for assessment in trace.data.assessments:
        if assessment.name == "expected_match_id":
            human_match = assessment.value
            if llm_match == human_match:
                correct_count += 1

accuracy = correct_count / len(labeled_traces)
print(f"LLM Accuracy: {accuracy*100:.1f}%")

# Analyze by confidence bucket
buckets = {"high": [], "medium": [], "low": []}
for trace in labeled_traces:
    conf = trace.data.response["confidence"]
    if conf >= 0.8:
        buckets["high"].append(trace)
    elif conf >= 0.5:
        buckets["medium"].append(trace)
    else:
        buckets["low"].append(trace)

for bucket, traces in buckets.items():
    correct = sum(1 for t in traces if llm_matches_human_label(t))
    print(f"{bucket.capitalize()} confidence accuracy: {correct/len(traces)*100:.1f}%")
```

---

## 📊 Evaluation with Labeled Data

### **Compare Models Using Ground Truth**

```python
import mlflow

# Get labeled test set
test_traces = mlflow.search_traces(
    filter_string="metadata.labeled = 'true' AND metadata.split = 'test'",
    max_results=500
)

# Prepare evaluation data
eval_data = []
for trace in test_traces:
    # Get human label
    human_match = None
    for assessment in trace.data.assessments:
        if assessment.name == "expected_match_id":
            human_match = assessment.value
    
    if human_match:
        eval_data.append({
            "inputs": trace.data.request["item_name"],
            "predictions": trace.data.response["matched_id"],
            "targets": human_match,  # Ground truth
            "confidence": trace.data.response["confidence"]
        })

eval_df = pd.DataFrame(eval_data)

# Run MLflow evaluation
results = mlflow.evaluate(
    data=eval_df,
    predictions="predictions",
    targets="targets",
    model_type="question-answering",  # Uses exact_match metric
    extra_metrics=[
        mlflow.metrics.accuracy(),
        mlflow.metrics.precision(),
        mlflow.metrics.recall()
    ]
)

print(results.metrics)
# Output: {'exact_match': 0.82, 'accuracy': 0.82, ...}
```

---

## 🚀 Best Practices

### 1. **Stratified Sampling**
Don't label everything - use smart sampling:
- **High confidence** (≥0.8): Sample 10% for validation
- **Medium confidence** (0.5-0.8): Sample 30%
- **Low confidence** (<0.5): Label 100% (most errors here)

### 2. **Inter-Rater Agreement**
Have 2+ reviewers label the same subset:

```python
# Calculate Cohen's Kappa for agreement
from sklearn.metrics import cohen_kappa_score

reviewer_a_labels = [...]  # Labels from reviewer A
reviewer_b_labels = [...]  # Labels from reviewer B (same traces)

kappa = cohen_kappa_score(reviewer_a_labels, reviewer_b_labels)
print(f"Inter-rater agreement: {kappa:.3f}")
# κ > 0.8 = strong agreement
# κ > 0.6 = moderate agreement
# κ < 0.4 = need to revise labeling guidelines
```

### 3. **Active Learning**
Prioritize labeling the most informative examples:

```python
# Label examples where LLM is most uncertain
uncertain_traces = mlflow.search_traces(
    filter_string="attributes.confidence >= 0.45 AND attributes.confidence <= 0.55",
    order_by=["timestamp DESC"],
    max_results=500
)

# Or examples where candidate scores are very close
close_matches = mlflow.search_traces(
    filter_string="attributes.top2_score_diff < 0.1",  # Top 2 candidates very similar
    max_results=500
)
```

### 4. **Labeling Guidelines Document**

Create clear rules for reviewers:

```markdown
# Product Matching Labeling Guidelines

## When to mark "exact_match":
- Same brand, product, size, flavor
- Only packaging/language differences are acceptable

## When to mark "equivalent_product":
- Same brand and product, but different size (e.g., 1.5L vs 2L)
- Different packaging (bottle vs can)

## When to mark "no_match":
- Different brand
- Different product category
- Completely unrelated item

## Edge Cases:
- **Multi-packs**: Count as different product (6-pack vs single)
- **Regional variants**: Consider as equivalent if same product
- **Discontinued products**: Mark "no_match" if Lotuss doesn't carry anymore
```

### 5. **Versioning Your Labels**

```python
# Track label changes over time
expectation_v2 = Expectation(
    name="expected_match_id",
    value="LOT_NEW_ID",  # Updated label
    source=source,
    metadata={
        "label_version": "2.0",
        "previous_value": "LOT_OLD_ID",
        "update_reason": "Found more accurate match",
        "updated_by": "senior_reviewer@lotuss.com",
        "update_date": "2026-03-15"
    }
)

# Override old label
mlflow.override_feedback(
    trace_id="trace_123",
    assessment_id="old_assessment_id",
    value="LOT_NEW_ID",
    rationale="Corrected after expert review"
)
```

---

## 📚 Official Databricks Resources

### Key Documentation Pages

1. **MLflow Evaluation API**
   - https://mlflow.org/docs/latest/python_api/mlflow.html#mlflow.evaluate
   - Core evaluation framework

2. **Assessment APIs**
   - `mlflow.log_assessment()` - Log ground truth or feedback
   - `mlflow.log_expectation()` - Log expected outcomes
   - `mlflow.log_feedback()` - Log quality ratings
   - `mlflow.update_assessment()` - Update existing labels
   - `mlflow.override_feedback()` - Correct previous labels

3. **Search & Query APIs**
   - `mlflow.search_traces()` - Find traces to label
   - `mlflow.get_trace()` - Get trace details
   - Filter by metadata, session, confidence, etc.

4. **Databricks Notebooks**
   - https://docs.databricks.com/en/mlflow/llm-evaluate.html
   - Example labeling workflows

### Databricks-Specific Features

In **Databricks notebooks**, you get additional UI features:
- **Built-in labeling UI** in the Experiments page
- **Collaborative labeling** - multiple users can label simultaneously
- **Label export to Delta tables** for analysis
- **Integration with Unity Catalog** for governance

---

## 🔍 Inspect Your Current Experiment

Let's check what's in your experiment:

```bash
# Get experiment details
databricks experiments get-experiment 670088752985742 --output json | jq '.'

# Search for any existing assessments
databricks api --method GET /api/2.0/mlflow/assessments/search \
  --data '{"experiment_ids": ["670088752985742"]}'
```

---

## 💡 Next Steps for Your Project

### Immediate Actions

1. **Extract 500 traces for labeling**
   ```python
   mlflow.search_traces(
       experiment_ids=["670088752985742"],
       max_results=500,
       order_by=["timestamp DESC"]
   )
   ```

2. **Create CSV for reviewers**
   - Include: trace_id, makro_name, llm_match, confidence, top_5_candidates
   - Add columns: reviewer_match, quality_score, notes

3. **Upload first batch of labels**
   ```python
   for row in annotations:
       mlflow.log_expectation(
           trace_id=row["trace_id"],
           name="expected_match_id",
           value=row["reviewer_match"]
       )
   ```

4. **Calculate baseline accuracy**
   ```python
   # Compare LLM vs human labels
   accuracy = compute_accuracy(llm_predictions, human_labels)
   ```

### Long-term Strategy

1. **Week 1-2**: Label 500 samples (stratified by confidence)
2. **Week 3**: Analyze results, refine prompt/model
3. **Week 4**: Re-run LLM on full dataset with improvements
4. **Week 5-6**: Label another 500 samples to measure improvement
5. **Week 7**: Final model selection and deployment

Would you like me to:
1. Create the CSV export script for your traces?
2. Build a simple Streamlit labeling UI?
3. Set up the bulk upload script for annotations?
4. Generate a labeling schema specific to your product categories?
