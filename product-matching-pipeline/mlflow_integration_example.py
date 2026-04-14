# Databricks notebook source
# MAGIC %md
# MAGIC # Product Matching Pipeline with MLflow Integration
# MAGIC
# MAGIC This notebook demonstrates how to integrate MLflow for:
# MAGIC - Experiment tracking
# MAGIC - Model versioning
# MAGIC - Metrics logging
# MAGIC - Artifact management

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Setup MLflow

# COMMAND ----------

import mlflow
import mlflow.pyfunc
from mlflow.tracking import MlflowClient
from mlflow.models.signature import infer_signature
import numpy as np
import time
from datetime import datetime

# Set experiment name
mlflow.set_experiment("/Users/your_username/product_matching_experiments")

# Initialize MLflow client
client = MlflowClient()

print("✓ MLflow configured")
print(f"  Tracking URI: {mlflow.get_tracking_uri()}")
print(f"  Experiment: {mlflow.get_experiment_by_name('/Users/your_username/product_matching_experiments')}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Start MLflow Run with Parameters

# COMMAND ----------

# Run configuration notebook
%run ./0-setup-and-config

# Start MLflow run
with mlflow.start_run(run_name=f"vector_search_retrieval_{datetime.now().strftime('%Y%m%d_%H%M')}") as run:
    
    # Log parameters
    mlflow.log_param("retrieval_method", "databricks_vector_search")
    mlflow.log_param("embedding_model", "BAAI/bge-small-en-v1.5")
    mlflow.log_param("cross_encoder_model", "BAAI/bge-reranker-v2-m3")
    mlflow.log_param("vector_search_endpoint", "product_matching_endpoint")
    mlflow.log_param("search_k", 20)
    mlflow.log_param("rerank_k", 10)
    mlflow.log_param("source_items", "makro")
    mlflow.log_param("competitor_items", "lotuss")
    mlflow.log_param("cluster_node_type", "Standard_E4as_v4")
    
    # Store run ID for later use
    run_id = run.info.run_id
    print(f"✓ MLflow run started: {run_id}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Load Models and Log to MLflow

# COMMAND ----------

from sentence_transformers import CrossEncoder

print("Loading cross-encoder...")
ce = CrossEncoder("BAAI/bge-reranker-v2-m3")
print("✓ Cross-encoder loaded")

# Log model info
with mlflow.start_run(run_id=run_id):
    mlflow.log_param("cross_encoder_max_length", ce.max_length)
    mlflow.log_param("cross_encoder_device", str(ce.device))
    
    # Log model size
    import torch
    model_size_mb = sum(p.numel() * p.element_size() for p in ce.model.parameters()) / (1024 * 1024)
    mlflow.log_metric("cross_encoder_model_size_mb", model_size_mb)
    
    print(f"  Model size: {model_size_mb:.1f} MB")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Retrieval with MLflow Metrics Logging

# COMMAND ----------

from typing import List, Dict
from databricks.vector_search.client import VectorSearchClient

vsc = VectorSearchClient(disable_notice=True)

def retrieve_and_rerank_with_mlflow(
    item_id: str,
    item_name: str,
    item_embedding: List[float],
    search_k: int = 20,
    rerank_k: int = 10,
    log_metrics: bool = False
) -> tuple:
    """
    Retrieve and rerank with optional MLflow metrics logging
    Returns: (candidates, metrics_dict)
    """
    
    start_time = time.time()
    
    # 1. Vector Search
    vs_start = time.time()
    results = vsc.get_index(
        endpoint_name=VECTOR_SEARCH_ENDPOINT_NAME,
        index_name=VECTOR_INDEX_NAME
    ).similarity_search(
        query_vector=item_embedding,
        columns=["item_id", "item_desc", "entity_name"],
        filters={"entity_name": "lotuss"},
        num_results=search_k
    )
    vs_time = time.time() - vs_start
    
    # 2. Parse results
    candidates = []
    data_array = results.get('result', {}).get('data_array', [])
    retrieval_scores = []
    
    for row in data_array:
        retrieval_scores.append(row[3])
        candidates.append({
            'competitor_item_id': row[0],
            'competitor_product_name': row[1],
            'entity_name': row[2],
            'retrieval_score': row[3]
        })
    
    if not candidates:
        return [], {}
    
    # 3. Rerank
    rerank_start = time.time()
    pairs = [(item_name, c['competitor_product_name']) for c in candidates]
    rerank_scores_raw = ce.predict(pairs)
    rerank_time = time.time() - rerank_start
    
    rerank_scores = []
    for candidate, score in zip(candidates, rerank_scores_raw):
        candidate['rerank_score'] = float(score)
        rerank_scores.append(float(score))
    
    # 4. Sort and take top-k
    reranked = sorted(candidates, key=lambda x: x['rerank_score'], reverse=True)[:rerank_k]
    
    total_time = time.time() - start_time
    
    # Collect metrics
    metrics = {
        'vector_search_time_sec': vs_time,
        'rerank_time_sec': rerank_time,
        'total_time_sec': total_time,
        'retrieval_score_min': min(retrieval_scores) if retrieval_scores else 0,
        'retrieval_score_max': max(retrieval_scores) if retrieval_scores else 0,
        'retrieval_score_mean': np.mean(retrieval_scores) if retrieval_scores else 0,
        'rerank_score_min': min(rerank_scores) if rerank_scores else 0,
        'rerank_score_max': max(rerank_scores) if rerank_scores else 0,
        'rerank_score_mean': np.mean(rerank_scores) if rerank_scores else 0,
        'candidates_retrieved': len(candidates),
        'candidates_after_rerank': len(reranked)
    }
    
    return reranked, metrics

print("✓ Retrieval function with MLflow metrics ready")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Process Items with MLflow Tracking

# COMMAND ----------

# Load source items
df_source = spark.table(TABLES['embeddings']).filter(F.col("entity_name") == "makro")

# For demonstration, process a sample (or use checkpointed approach for full run)
sample_size = 100  # Change to full dataset: df_source.count()
source_items = df_source.limit(sample_size).collect()

print(f"Processing {len(source_items)} items with MLflow tracking...")

# Metrics accumulators
all_metrics = []
results_batch = []

start_time = time.time()

for idx, item in enumerate(source_items):
    # Retrieve and rerank
    candidates, metrics = retrieve_and_rerank_with_mlflow(
        item_id=item.item_id,
        item_name=item.item_desc,
        item_embedding=item.item_desc_embedding,
        search_k=20,
        rerank_k=10,
        log_metrics=True
    )
    
    all_metrics.append(metrics)
    
    # Store results
    for candidate in candidates:
        results_batch.append({
            'company_name': 'makro',
            'item_id': item.item_id,
            'product_name': item.item_desc,
            'competitor_name': 'lotuss',
            'competitor_item_id': candidate['competitor_item_id'],
            'competitor_product_name': candidate['competitor_product_name'],
            'retrieval_score': float(candidate['retrieval_score']),
            'rerank_score': float(candidate['rerank_score'])
        })
    
    # Log metrics every 10 items
    if (idx + 1) % 10 == 0:
        print(f"  Processed {idx+1}/{len(source_items)} items...")

elapsed = time.time() - start_time

print(f"\n✓ Processing complete: {len(source_items)} items in {elapsed:.1f} seconds")
print(f"  Rate: {len(source_items)/elapsed:.1f} items/sec")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. Log Aggregate Metrics to MLflow

# COMMAND ----------

with mlflow.start_run(run_id=run_id):
    
    # Processing metrics
    mlflow.log_metric("total_items_processed", len(source_items))
    mlflow.log_metric("total_processing_time_sec", elapsed)
    mlflow.log_metric("processing_rate_items_per_sec", len(source_items)/elapsed)
    mlflow.log_metric("avg_time_per_item_sec", elapsed/len(source_items))
    
    # Aggregate retrieval metrics
    if all_metrics:
        mlflow.log_metric("avg_vector_search_time_sec", np.mean([m['vector_search_time_sec'] for m in all_metrics]))
        mlflow.log_metric("avg_rerank_time_sec", np.mean([m['rerank_time_sec'] for m in all_metrics]))
        mlflow.log_metric("avg_total_time_sec", np.mean([m['total_time_sec'] for m in all_metrics]))
        
        mlflow.log_metric("avg_retrieval_score_min", np.mean([m['retrieval_score_min'] for m in all_metrics]))
        mlflow.log_metric("avg_retrieval_score_max", np.mean([m['retrieval_score_max'] for m in all_metrics]))
        mlflow.log_metric("avg_retrieval_score_mean", np.mean([m['retrieval_score_mean'] for m in all_metrics]))
        
        mlflow.log_metric("avg_rerank_score_min", np.mean([m['rerank_score_min'] for m in all_metrics]))
        mlflow.log_metric("avg_rerank_score_max", np.mean([m['rerank_score_max'] for m in all_metrics]))
        mlflow.log_metric("avg_rerank_score_mean", np.mean([m['rerank_score_mean'] for m in all_metrics]))
        
        mlflow.log_metric("avg_candidates_retrieved", np.mean([m['candidates_retrieved'] for m in all_metrics]))
        mlflow.log_metric("avg_candidates_after_rerank", np.mean([m['candidates_after_rerank'] for m in all_metrics]))
    
    # Result metrics
    total_candidates = len(results_batch)
    mlflow.log_metric("total_candidate_pairs", total_candidates)
    mlflow.log_metric("avg_candidates_per_item", total_candidates / len(source_items))
    
    print("✓ Metrics logged to MLflow")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 7. Log Sample Results as Artifacts

# COMMAND ----------

import pandas as pd
import json

with mlflow.start_run(run_id=run_id):
    
    # Save sample results as CSV artifact
    df_results = pd.DataFrame(results_batch[:100])  # First 100 results
    df_results.to_csv("/tmp/sample_results.csv", index=False)
    mlflow.log_artifact("/tmp/sample_results.csv", "sample_results")
    
    # Save metrics as JSON artifact
    with open("/tmp/metrics_details.json", "w") as f:
        json.dump(all_metrics, f, indent=2)
    mlflow.log_artifact("/tmp/metrics_details.json", "metrics")
    
    # Log score distributions as plot
    import matplotlib.pyplot as plt
    
    fig, axes = plt.subplots(2, 2, figsize=(12, 10))
    
    # Retrieval scores
    retrieval_scores = [r['retrieval_score'] for r in results_batch]
    axes[0, 0].hist(retrieval_scores, bins=50, edgecolor='black')
    axes[0, 0].set_title('Retrieval Score Distribution')
    axes[0, 0].set_xlabel('Score')
    axes[0, 0].set_ylabel('Frequency')
    
    # Rerank scores
    rerank_scores = [r['rerank_score'] for r in results_batch]
    axes[0, 1].hist(rerank_scores, bins=50, edgecolor='black')
    axes[0, 1].set_title('Rerank Score Distribution')
    axes[0, 1].set_xlabel('Score')
    axes[0, 1].set_ylabel('Frequency')
    
    # Processing times
    vs_times = [m['vector_search_time_sec'] for m in all_metrics]
    axes[1, 0].hist(vs_times, bins=30, edgecolor='black', color='green')
    axes[1, 0].set_title('Vector Search Time Distribution')
    axes[1, 0].set_xlabel('Time (seconds)')
    axes[1, 0].set_ylabel('Frequency')
    
    rerank_times = [m['rerank_time_sec'] for m in all_metrics]
    axes[1, 1].hist(rerank_times, bins=30, edgecolor='black', color='orange')
    axes[1, 1].set_title('Rerank Time Distribution')
    axes[1, 1].set_xlabel('Time (seconds)')
    axes[1, 1].set_ylabel('Frequency')
    
    plt.tight_layout()
    plt.savefig("/tmp/score_distributions.png", dpi=150, bbox_inches='tight')
    mlflow.log_artifact("/tmp/score_distributions.png", "visualizations")
    plt.close()
    
    print("✓ Artifacts logged to MLflow")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 8. Register Cross-Encoder Model in MLflow

# COMMAND ----------

# Create a custom PyFunc model wrapper for the cross-encoder
class CrossEncoderWrapper(mlflow.pyfunc.PythonModel):
    
    def load_context(self, context):
        from sentence_transformers import CrossEncoder
        self.model = CrossEncoder(context.artifacts["model_path"])
    
    def predict(self, context, model_input):
        # model_input should be a DataFrame with 'text_a' and 'text_b' columns
        pairs = list(zip(model_input['text_a'], model_input['text_b']))
        scores = self.model.predict(pairs)
        return scores

# Log the model
with mlflow.start_run(run_id=run_id):
    
    # Save cross-encoder locally
    import tempfile
    import shutil
    
    with tempfile.TemporaryDirectory() as tmpdir:
        model_path = f"{tmpdir}/cross_encoder"
        ce.save(model_path)
        
        # Create sample input for signature
        sample_input = pd.DataFrame({
            'text_a': ['Product A', 'Product B'],
            'text_b': ['Product X', 'Product Y']
        })
        sample_output = ce.predict([('Product A', 'Product X'), ('Product B', 'Product Y')])
        signature = infer_signature(sample_input, sample_output)
        
        # Log model
        mlflow.pyfunc.log_model(
            artifact_path="cross_encoder_model",
            python_model=CrossEncoderWrapper(),
            artifacts={"model_path": model_path},
            signature=signature,
            registered_model_name="product_matching_cross_encoder"
        )
    
    print("✓ Cross-encoder model registered in MLflow")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 9. View MLflow Experiment UI

# COMMAND ----------

print("=" * 70)
print("MLFLOW RUN SUMMARY")
print("=" * 70)
print(f"Run ID: {run_id}")
print(f"Experiment: /Users/your_username/product_matching_experiments")
print()
print("To view in MLflow UI:")
print("1. Go to 'Machine Learning' > 'Experiments' in Databricks")
print("2. Find your experiment")
print("3. Click on the run to see:")
print("   - Parameters (models, search_k, rerank_k, etc.)")
print("   - Metrics (scores, times, rates)")
print("   - Artifacts (sample results, visualizations)")
print("   - Registered models")
print("=" * 70)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 10. Compare Different Experiments

# COMMAND ----------

# Example: Compare different reranking approaches
experiments = [
    {"name": "baseline", "search_k": 20, "rerank_k": 10},
    {"name": "more_candidates", "search_k": 50, "rerank_k": 10},
    {"name": "more_reranked", "search_k": 20, "rerank_k": 20}
]

print("Example: How to compare experiments")
print("=" * 70)
print()
print("You can now run multiple experiments with different parameters:")
print()
for exp in experiments:
    print(f"Experiment: {exp['name']}")
    print(f"  search_k: {exp['search_k']}, rerank_k: {exp['rerank_k']}")
print()
print("MLflow will track all metrics for comparison in the UI!")
print("=" * 70)
