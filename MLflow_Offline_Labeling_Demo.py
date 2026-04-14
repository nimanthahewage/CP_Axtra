# Databricks notebook source
# MAGIC %md
# MAGIC # MLflow Offline Labeling Demo
# MAGIC ## Complete Workflow for Human Evaluation of LLM Outputs
# MAGIC 
# MAGIC **Use Case:** Product Matching - Makro to Lotuss
# MAGIC 
# MAGIC **Workflow (uses MLflow Experiment and Logging):**
# MAGIC 1. Create or set MLflow experiment
# MAGIC 2. Log LLM predictions with tracing
# MAGIC 3. Export traces for human review
# MAGIC 4. Create labeling CSV template
# MAGIC 5. Upload human labels as Assessments
# MAGIC 6. Evaluate accuracy and quality

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 1: Setup and Imports

# COMMAND ----------

import mlflow
from mlflow import MlflowClient
import pandas as pd
import json
from datetime import datetime
from mlflow.entities import Expectation, Feedback, AssessmentSource, AssessmentSourceType

# Demo safety switches
USE_MLFLOW = True   # Set True to log to MLflow
DRY_RUN = False     # When True, no MLflow writes even if USE_MLFLOW is True

mlflow.set_tracking_uri("databricks")
print(f"MLflow Version: {mlflow.__version__}")
print(f"Demo started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print(f"USE_MLFLOW: {USE_MLFLOW}")
print(f"DRY_RUN mode: {DRY_RUN} (no MLflow writes)")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 2: Create or Set MLflow Experiment
# MAGIC 
# MAGIC This demo uses MLflow experiments and tracing in the /Shared space.

# COMMAND ----------

EXPERIMENT_NAME = "/Shared/product_matching_offline_labeling_demo"
experiment_id = None

if USE_MLFLOW and not DRY_RUN:
    try:
        client = MlflowClient()
        experiment = client.get_experiment_by_name(EXPERIMENT_NAME)
        if experiment is None:
            experiment_id = client.create_experiment(EXPERIMENT_NAME)
            print("Experiment created in /Shared")
        else:
            experiment_id = experiment.experiment_id
            print("Experiment already exists in /Shared")

        if not experiment_id:
            raise RuntimeError("Failed to create or load experiment")

        mlflow.set_experiment(experiment_id=experiment_id)
        print(f"Using experiment: {EXPERIMENT_NAME}")
        print(f"   Experiment ID: {experiment_id}")
    except Exception as e:
        print(f"Error setting up experiment: {e}")
        raise
else:
    print("MLflow logging disabled or DRY_RUN enabled")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 3: Create Sample LLM Predictions
# MAGIC 
# MAGIC Simulate 5 product matches with varying confidence levels

# COMMAND ----------

# Sample data: Makro products and potential Lotuss matches
sample_products = [
    {
        "makro_id": "MK_00001",
        "makro_name": "Coca-Cola Zero Sugar 1.5L",
        "candidates": [
            {"id": "LOT_88888", "name": "Coca-Cola Zero Sugar 1.5L", "score": 0.95},
            {"id": "LOT_99999", "name": "Coca-Cola Zero Sugar 2L", "score": 0.89},
            {"id": "LOT_77777", "name": "Pepsi Zero Sugar 1.5L", "score": 0.82}
        ],
        "llm_match": "LOT_88888",
        "confidence": 0.92
    },
    {
        "makro_id": "MK_00002",
        "makro_name": "Nestle Milo 500g",
        "candidates": [
            {"id": "LOT_12345", "name": "Nestle Milo Powder 500g", "score": 0.88},
            {"id": "LOT_54321", "name": "Nestle Milo UHT 1L", "score": 0.75},
            {"id": "LOT_11111", "name": "Ovaltine Powder 500g", "score": 0.70}
        ],
        "llm_match": "LOT_54321",
        "confidence": 0.48
    },
    {
        "makro_id": "MK_00003",
        "makro_name": "Lay's Potato Chips Classic 150g",
        "candidates": [
            {"id": "LOT_22222", "name": "Lay's Classic Chips 150g", "score": 0.94},
            {"id": "LOT_33333", "name": "Lay's Classic Chips 100g", "score": 0.85},
            {"id": "LOT_44444", "name": "Pringles Original 150g", "score": 0.78}
        ],
        "llm_match": "LOT_22222",
        "confidence": 0.89
    },
    {
        "makro_id": "MK_00004",
        "makro_name": "Red Bull Energy Drink 250ml",
        "candidates": [
            {"id": "LOT_55555", "name": "Red Bull Original 250ml", "score": 0.96},
            {"id": "LOT_66666", "name": "Red Bull Sugar Free 250ml", "score": 0.90},
            {"id": "LOT_77778", "name": "Monster Energy 250ml", "score": 0.75}
        ],
        "llm_match": "LOT_55555",
        "confidence": 0.95
    },
    {
        "makro_id": "MK_00005",
        "makro_name": "Mama Instant Noodles Pork Flavor 60g",
        "candidates": [
            {"id": "LOT_88889", "name": "Mama Noodles Pork 60g", "score": 0.85},
            {"id": "LOT_99990", "name": "Mama Noodles Tom Yum 60g", "score": 0.80},
            {"id": "LOT_11112", "name": "Wai Wai Noodles Pork 60g", "score": 0.77}
        ],
        "llm_match": "LOT_99990",
        "confidence": 0.55
    }
]

print(f"Created {len(sample_products)} sample product matches")
print(f"   Confidence range: {min(p['confidence'] for p in sample_products):.2f} - {max(p['confidence'] for p in sample_products):.2f}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 4: Build Offline Labeling Dataset (No MLflow)
# MAGIC 
# MAGIC Create a local list of "trace-like" records for offline labeling

# COMMAND ----------

offline_traces = []
trace_ids = []

if USE_MLFLOW and not DRY_RUN:
    with mlflow.start_run(run_name=f"demo_llm_matching_{datetime.now().strftime('%Y%m%d_%H%M%S')}") as run:
        mlflow.log_params({
            "llm_model": "Claude Haiku 4.5",
            "temperature": 0.3,
            "max_tokens": 300,
            "items_processed": len(sample_products),
            "purpose": "offline_labeling_demo"
        })

        for product in sample_products:
            with mlflow.start_span(name="llm_product_matching") as span:
                span.set_inputs({
                    "makro_id": product["makro_id"],
                    "makro_name": product["makro_name"],
                    "candidates": product["candidates"],
                    "model": "Claude Haiku 4.5"
                })
                span.set_outputs({
                    "matched_id": product["llm_match"],
                    "confidence": product["confidence"],
                    "status": "success"
                })
                span.set_attributes({
                    "confidence": product["confidence"],
                    "makro_id": product["makro_id"],
                    "matched_id": product["llm_match"],
                    "demo_run_id": run.info.run_id
                })

        confidences = [p["confidence"] for p in sample_products]
        mlflow.log_metrics({
            "avg_confidence": sum(confidences) / len(confidences),
            "min_confidence": min(confidences),
            "max_confidence": max(confidences),
            "high_confidence_rate": sum(1 for c in confidences if c >= 0.8) / len(confidences),
            "low_confidence_rate": sum(1 for c in confidences if c < 0.5) / len(confidences)
        })

        run_id = run.info.run_id
        print(f"Created {len(sample_products)} traces in run: {run_id}")
        print(f"   Avg confidence: {sum(confidences)/len(confidences):.2f}")
        print(f"   High confidence (>=0.8): {sum(1 for c in confidences if c >= 0.8)}/{len(confidences)}")
        print(f"   Low confidence (<0.5): {sum(1 for c in confidences if c < 0.5)}/{len(confidences)}")
else:
    for i, product in enumerate(sample_products, start=1):
        offline_traces.append({
            "trace_id": f"trace_{i:04d}",
            "request": {
                "makro_id": product["makro_id"],
                "makro_name": product["makro_name"],
                "candidates": product["candidates"],
                "model": "Claude Haiku 4.5"
            },
            "response": {
                "matched_id": product["llm_match"],
                "confidence": product["confidence"],
                "status": "success"
            },
            "attributes": {
                "confidence": product["confidence"],
                "makro_id": product["makro_id"],
                "matched_id": product["llm_match"]
            }
        })

    confidences = [p["confidence"] for p in sample_products]
    print(f"Created {len(sample_products)} offline traces")
    print(f"   Avg confidence: {sum(confidences)/len(confidences):.2f}")
    print(f"   High confidence (>=0.8): {sum(1 for c in confidences if c >= 0.8)}/{len(confidences)}")
    print(f"   Low confidence (<0.5): {sum(1 for c in confidences if c < 0.5)}/{len(confidences)}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 5: Export Traces for Labeling
# MAGIC 
# MAGIC Pull traces from MLflow (or use offline traces if MLflow is disabled)

# COMMAND ----------

if USE_MLFLOW and not DRY_RUN:
    traces = []
    filter_string = f"run = '{run_id}'" if 'run_id' in locals() else None
    mlflow_traces = mlflow.search_traces(
        experiment_ids=[experiment_id],
        filter_string=filter_string,
        max_results=100
    )

    if isinstance(mlflow_traces, pd.DataFrame):
        for _, row in mlflow_traces.iterrows():
            traces.append({
                "trace_id": row.get("trace_id"),
                "request": row.get("request"),
                "response": row.get("response"),
                "attributes": row.get("attributes")
            })
    else:
        for t in mlflow_traces:
            traces.append({
                "trace_id": t.info.trace_id,
                "request": t.data.request,
                "response": t.data.response,
                "attributes": t.data.attributes
            })
    print(f"Found {len(traces)} traces in MLflow")
else:
    traces = offline_traces
    print(f"Found {len(traces)} offline traces to label")

if len(traces) > 0:
    print("\nSample trace structure:")
    trace = traces[0]
    print(f"   Trace ID: {trace['trace_id']}")
    print(f"   Has inputs: {'request' in trace}")
    print(f"   Has outputs: {'response' in trace}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 6: Create Labeling CSV Template
# MAGIC 
# MAGIC Export data to CSV for human reviewers

# COMMAND ----------

# Create labeling DataFrame
labeling_data = []

for trace in traces:
    # Format candidates for display
    candidates_str = " | ".join([
        f"{c['id']}: {c['name']}"
        for c in trace["request"]["candidates"][:5]
    ])
    
    labeling_data.append({
        "trace_id": trace["trace_id"],
        "makro_id": trace["request"]["makro_id"],
        "makro_name": trace["request"]["makro_name"],
        "llm_matched_id": trace["response"]["matched_id"],
        "llm_confidence": trace["response"]["confidence"],
        "top_candidates": candidates_str,
        "reviewer_match": "",  # To be filled by human
        "match_quality": "",   # To be filled by human (0-1)
        "notes": ""             # To be filled by human
    })

df_labeling = pd.DataFrame(labeling_data)

# Save to CSV
csv_filename = f"product_matches_to_label_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
df_labeling.to_csv(csv_filename, index=False)

print(f"Created labeling CSV: {csv_filename}")
print(f"   Rows: {len(df_labeling)}")
print(f"   Columns: {', '.join(df_labeling.columns)}")
print("\nFirst 3 rows to label:")
display(df_labeling.head(3))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 7: Simulate Human Labeling
# MAGIC 
# MAGIC For demo purposes, we'll create sample labels

# COMMAND ----------

# Simulate human review (in real scenario, humans would fill this in Excel/Google Sheets)
label_trace_ids = df_labeling["trace_id"].head(5).tolist()
human_labels = [
    {"trace_id": label_trace_ids[0], "reviewer_match": "LOT_88888", "match_quality": 1.0, "notes": "Perfect match"},
    {"trace_id": label_trace_ids[1], "reviewer_match": "LOT_12345", "match_quality": 0.8, "notes": "LLM picked UHT instead of powder"},
    {"trace_id": label_trace_ids[2], "reviewer_match": "LOT_22222", "match_quality": 1.0, "notes": "Correct"},
    {"trace_id": label_trace_ids[3], "reviewer_match": "LOT_55555", "match_quality": 1.0, "notes": "Perfect match"},
    {"trace_id": label_trace_ids[4], "reviewer_match": "LOT_88889", "match_quality": 0.7, "notes": "LLM picked wrong flavor"},
]

# Create reviewed DataFrame
df_reviewed = df_labeling.copy()
for label in human_labels:
    idx = df_reviewed[df_reviewed["trace_id"] == label["trace_id"]].index
    if len(idx) > 0:
        df_reviewed.loc[idx[0], "reviewer_match"] = label["reviewer_match"]
        df_reviewed.loc[idx[0], "match_quality"] = label["match_quality"]
        df_reviewed.loc[idx[0], "notes"] = label["notes"]

# Save reviewed CSV
reviewed_filename = f"product_matches_REVIEWED_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
df_reviewed.to_csv(reviewed_filename, index=False)

print("Simulated human review completed")
print(f"   Saved to: {reviewed_filename}")
print(f"   Labels provided: {len(human_labels)}")
print("\nReviewed data:")
display(df_reviewed[df_reviewed["reviewer_match"] != ""])

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 8: Upload Labels to MLflow (Assessments)
# MAGIC 
# MAGIC Store human labels in MLflow so they appear in the Experiment UI

# COMMAND ----------

if USE_MLFLOW and not DRY_RUN:
    df_annotations = df_reviewed[df_reviewed["reviewer_match"] != ""].copy()

    source = AssessmentSource(
        source_type=AssessmentSourceType.HUMAN,
        source_id="demo_reviewer@lotuss.com"
    )

    uploaded = 0
    for _, row in df_annotations.iterrows():
        trace_id = row["trace_id"]

        expectation = Expectation(
            name="expected_match_id",
            value=row["reviewer_match"],
            source=source,
            metadata={
                "makro_id": row["makro_id"],
                "llm_was_correct": row["reviewer_match"] == row["llm_matched_id"],
                "review_date": datetime.now().strftime("%Y-%m-%d"),
                "reviewer_notes": row["notes"]
            }
        )

        feedback = Feedback(
            name="match_quality",
            value=float(row["match_quality"]),
            rationale=row["notes"],
            source=source
        )

        mlflow.log_assessment(trace_id=trace_id, assessment=expectation)
        mlflow.log_feedback(trace_id=trace_id, feedback=feedback)
        uploaded += 1

    print(f"Uploaded {uploaded} labels to MLflow")
else:
    print("MLflow upload skipped (USE_MLFLOW=False or DRY_RUN=True)")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 9: Evaluate LLM Performance
# MAGIC 
# MAGIC Calculate accuracy metrics based on human labels

# COMMAND ----------

# Calculate accuracy
df_eval = df_reviewed[df_reviewed["reviewer_match"] != ""].copy()

# Mark correct predictions
df_eval["is_correct"] = df_eval["llm_matched_id"] == df_eval["reviewer_match"]

# Overall metrics
total_labels = len(df_eval)
correct_count = df_eval["is_correct"].sum()
accuracy = correct_count / total_labels if total_labels > 0 else 0

print("\n" + "="*60)
print("LLM PERFORMANCE EVALUATION")
print("="*60)

print("\nOverall Metrics:")
print(f"   Total Predictions: {total_labels}")
print(f"   Correct Predictions: {correct_count}")
print(f"   Accuracy: {accuracy*100:.1f}%")

# Accuracy by confidence bucket
print("\nAccuracy by Confidence Level:")
for threshold, label in [(0.8, "High"), (0.5, "Medium"), (0.0, "All")]:
    subset = df_eval[df_eval["llm_confidence"] >= threshold]
    if len(subset) > 0:
        subset_acc = subset["is_correct"].sum() / len(subset)
        print(f"   {label} (>={threshold}): {subset_acc*100:.1f}% accuracy ({len(subset)} items)")

# Average quality score
avg_quality = df_eval["match_quality"].astype(float).mean()
print(f"\nAverage Match Quality: {avg_quality:.2f} / 1.0")

# Error analysis
errors = df_eval[~df_eval["is_correct"]]
if len(errors) > 0:
    print(f"\nErrors Found ({len(errors)} items):")
    for idx, row in errors.iterrows():
        print(f"   - {row['makro_name']}")
        print(f"     LLM: {row['llm_matched_id']} (conf: {row['llm_confidence']:.2f})")
        print(f"     Correct: {row['reviewer_match']}")
        print(f"     Issue: {row['notes']}\n")

print("="*60)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 10: Visualize Results

# COMMAND ----------

import matplotlib.pyplot as plt

# Create visualizations
fig, axes = plt.subplots(1, 3, figsize=(15, 4))

# Plot 1: Accuracy by Confidence
confidence_bins = [0, 0.5, 0.8, 1.0]
bin_labels = ["Low\n(<0.5)", "Medium\n(0.5-0.8)", "High\n(>=0.8)"]
df_eval["conf_bucket"] = pd.cut(df_eval["llm_confidence"], bins=confidence_bins, labels=bin_labels)
accuracy_by_conf = df_eval.groupby("conf_bucket")["is_correct"].mean()

axes[0].bar(range(len(accuracy_by_conf)), accuracy_by_conf.values * 100, color=['red', 'orange', 'green'])
axes[0].set_xticks(range(len(accuracy_by_conf)))
axes[0].set_xticklabels(accuracy_by_conf.index)
axes[0].set_ylabel("Accuracy (%)")
axes[0].set_title("LLM Accuracy by Confidence Level")
axes[0].set_ylim(0, 100)
axes[0].grid(axis='y', alpha=0.3)

# Plot 2: Match Quality Distribution
quality_bins = [0, 0.5, 0.8, 1.0]
quality_counts = pd.cut(df_eval["match_quality"].astype(float), bins=quality_bins).value_counts().sort_index()
axes[1].bar(range(len(quality_counts)), quality_counts.values, color=['red', 'orange', 'green'])
axes[1].set_xticks(range(len(quality_counts)))
axes[1].set_xticklabels(["Low\n(0-0.5)", "Medium\n(0.5-0.8)", "High\n(0.8-1.0)"])
axes[1].set_ylabel("Count")
axes[1].set_title("Match Quality Distribution")
axes[1].grid(axis='y', alpha=0.3)

# Plot 3: Correct vs Incorrect
correct_counts = df_eval["is_correct"].value_counts()
axes[2].pie(correct_counts.values, labels=["Incorrect", "Correct"], autopct='%1.1f%%', colors=['#ff6b6b', '#51cf66'])
axes[2].set_title("Overall LLM Accuracy")

plt.tight_layout()
plt.savefig("llm_evaluation_results.png", dpi=150, bbox_inches='tight')
print("\nSaved visualization: llm_evaluation_results.png")
display(plt.show())

# COMMAND ----------

# MAGIC %md
# MAGIC ## Summary: Complete Offline Labeling Workflow
# MAGIC 
# MAGIC ### What We Demonstrated:
# MAGIC 
# MAGIC 1. **Setup MLflow Experiment** - Created dedicated experiment for offline labeling
# MAGIC 2. **Create Traces** - Logged LLM predictions with full context
# MAGIC 3. **Export for Labeling** - Generated CSV with all necessary information
# MAGIC 4. **Human Review** - Simulated reviewer workflow
# MAGIC 5. **Evaluate Performance** - Calculated accuracy and quality metrics
# MAGIC 6. **Visualize Results** - Created charts for presentation
# MAGIC 
# MAGIC **Note:** This demo logs traces and assessments to MLflow so they appear in the Experiment UI.
# MAGIC If you want a dry run, set `DRY_RUN = True`.
# MAGIC 
# MAGIC ### Files Created:
# MAGIC 
# MAGIC - `product_matches_to_label_*.csv` - For human reviewers
# MAGIC - `product_matches_REVIEWED_*.csv` - Completed labels
# MAGIC - `llm_evaluation_results.png` - Visualizations
# MAGIC 
# MAGIC ### Next Steps:
# MAGIC 
# MAGIC 1. Scale to more samples (600+)
# MAGIC 2. Integrate with production pipeline
# MAGIC 3. Set up continuous labeling workflow
# MAGIC 4. Implement confidence-based routing
# MAGIC 
# MAGIC ---
# MAGIC 
# MAGIC **Demo Complete!**
# MAGIC 
# MAGIC For questions or support:
# MAGIC - Contact: data-science-team@lotuss.com
# MAGIC - Documentation: [MLflow Docs](https://mlflow.org/docs/latest/)
# MAGIC - Slack: #mlflow-support
