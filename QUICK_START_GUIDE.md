# Quick Start: AI Gateway Migration Guide

## 🚀 Priority 1: Immediate Security Fixes

### 1. Replace Hardcoded API Keys (⚠️ CRITICAL)

**Files to Update:**
- `extracted/2-llm-matching.py` (lines with `GATEWAY_API_KEY`)

**Before:**
```python
GATEWAY_API_KEY = "llm_gw_PqzEcpC6qJohXAVxTtEFZQWOwRjI4qTy"
```

**After:**
```python
GATEWAY_API_KEY = dbutils.secrets.get(scope="ai-gateway", key="fmapi-key")
```

**Setup Databricks Secret:**
```bash
# In Databricks CLI or Workspace UI
databricks secrets create-scope ai-gateway
databricks secrets put-secret ai-gateway fmapi-key --string-value "llm_gw_PqzEcpC6qJohXAVxTtEFZQWOwRjI4qTy"
```

---

## 🔧 Priority 2: AI Gateway Integration

### 2. Migrate llm_match.py to Use Databricks AI Gateway

Create a new module: `extracted/llm_match_gateway.py`

```python
"""
Enhanced LLM matching with Databricks AI Gateway integration
Includes guardrails, monitoring, and cost tracking
"""

import json
import time
import re
from typing import List, Optional, Dict, Tuple
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.serving import ChatMessage, ChatMessageRole
import mlflow

class AIGatewayLLMClient:
    """
    Wrapper for Databricks AI Gateway with built-in guardrails and monitoring
    """
    
    def __init__(
        self,
        route_name: str,
        enable_guardrails: bool = True,
        enable_monitoring: bool = True,
        max_retries: int = 3
    ):
        self.w = WorkspaceClient()
        self.route_name = route_name
        self.enable_guardrails = enable_guardrails
        self.enable_monitoring = enable_monitoring
        self.max_retries = max_retries
        
        # Initialize monitoring
        if self.enable_monitoring:
            mlflow.set_experiment(f"/ai-gateway-monitoring/{route_name}")
    
    def _mask_pii_thai(self, text: str) -> Tuple[str, bool]:
        """
        Mask PII in Thai text
        Returns: (masked_text, pii_detected)
        """
        pii_detected = False
        masked = text
        
        # Thai phone numbers: 08x-xxx-xxxx, 09x-xxx-xxxx, 06x-xxx-xxxx
        if re.search(r'0[689]\d{8}', masked):
            masked = re.sub(r'0[689]\d{8}', '[PHONE]', masked)
            pii_detected = True
        
        # Thai ID cards: 13 digits
        if re.search(r'\b\d{13}\b', masked):
            masked = re.sub(r'\b\d{13}\b', '[ID]', masked)
            pii_detected = True
        
        # Email addresses
        if re.search(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', masked):
            masked = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[EMAIL]', masked)
            pii_detected = True
        
        return masked, pii_detected
    
    def _detect_prompt_injection(self, prompt: str) -> bool:
        """
        Detect potential prompt injection attempts
        """
        injection_patterns = [
            r'ignore previous instructions',
            r'disregard all prior',
            r'forget everything',
            r'you are now',
            r'new instructions:',
            r'system:\s*you',
        ]
        
        prompt_lower = prompt.lower()
        for pattern in injection_patterns:
            if re.search(pattern, prompt_lower):
                return True
        return False
    
    def predict(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        max_tokens: int = 300,
        top_p: float = 1.0,
        metadata: Optional[Dict] = None
    ) -> Dict:
        """
        Make prediction through AI Gateway with guardrails and monitoring
        """
        start_time = time.time()
        
        # Apply guardrails
        if self.enable_guardrails:
            for msg in messages:
                # Check for prompt injection
                if self._detect_prompt_injection(msg["content"]):
                    return {
                        "error": "prompt_injection_detected",
                        "message": "Potential prompt injection detected and blocked"
                    }
                
                # Mask PII
                masked_content, pii_found = self._mask_pii_thai(msg["content"])
                if pii_found:
                    msg["content"] = masked_content
                    if self.enable_monitoring:
                        mlflow.log_metric("pii_detections", 1)
        
        # Retry logic
        last_error = None
        for attempt in range(self.max_retries):
            try:
                # Call AI Gateway
                response = self.w.serving_endpoints.query(
                    name=self.route_name,
                    messages=[
                        ChatMessage(role=ChatMessageRole(msg["role"]), content=msg["content"])
                        for msg in messages
                    ],
                    temperature=temperature,
                    max_tokens=max_tokens,
                    top_p=top_p
                )
                
                # Extract response
                result = {
                    "content": response.choices[0].message.content,
                    "model": response.model,
                    "usage": {
                        "prompt_tokens": response.usage.prompt_tokens,
                        "completion_tokens": response.usage.completion_tokens,
                        "total_tokens": response.usage.total_tokens
                    }
                }
                
                # Calculate cost (approximate)
                cost_usd = self._calculate_cost(
                    result["model"],
                    result["usage"]["prompt_tokens"],
                    result["usage"]["completion_tokens"]
                )
                result["cost_usd"] = cost_usd
                
                # Log monitoring metrics
                if self.enable_monitoring:
                    latency_ms = (time.time() - start_time) * 1000
                    with mlflow.start_run(nested=True):
                        mlflow.log_metrics({
                            "latency_ms": latency_ms,
                            "prompt_tokens": result["usage"]["prompt_tokens"],
                            "completion_tokens": result["usage"]["completion_tokens"],
                            "total_tokens": result["usage"]["total_tokens"],
                            "cost_usd": cost_usd
                        })
                        mlflow.log_params({
                            "model": result["model"],
                            "temperature": temperature,
                            "max_tokens": max_tokens
                        })
                        if metadata:
                            mlflow.log_params(metadata)
                
                return result
            
            except Exception as e:
                last_error = e
                if attempt < self.max_retries - 1:
                    wait_time = 2 ** attempt  # Exponential backoff
                    time.sleep(wait_time)
                    continue
                else:
                    raise last_error
    
    def _calculate_cost(self, model: str, prompt_tokens: int, completion_tokens: int) -> float:
        """
        Calculate approximate cost based on token usage
        Prices as of Jan 2026 (update as needed)
        """
        pricing = {
            "gpt-4o": {"input": 2.50 / 1_000_000, "output": 10.00 / 1_000_000},
            "gpt-4o-mini": {"input": 0.15 / 1_000_000, "output": 0.60 / 1_000_000},
            "meta-llama/Llama-3.3-70B-Instruct-Turbo": {"input": 0.88 / 1_000_000, "output": 0.88 / 1_000_000},
            "gemini-2.5-flash": {"input": 0.075 / 1_000_000, "output": 0.30 / 1_000_000},
        }
        
        model_pricing = pricing.get(model, {"input": 1.0 / 1_000_000, "output": 3.0 / 1_000_000})
        
        cost = (prompt_tokens * model_pricing["input"]) + (completion_tokens * model_pricing["output"])
        return cost


# Example usage
def run_llm_matching_with_gateway(
    candidates_df,
    route_name: str = "product-matching-gpt4o",
    instruction: str = None,
    k_candidates: int = 5,
    temperature: float = 0.0,
    checkpoint_path: str = None,
    resume: bool = True
):
    """
    Run LLM matching using AI Gateway
    """
    client = AIGatewayLLMClient(
        route_name=route_name,
        enable_guardrails=True,
        enable_monitoring=True
    )
    
    # ... (rest of the matching logic using client.predict())
    pass
```

---

## 📊 Priority 3: Add MLflow Tracking

### 3. Instrument Pipeline with MLflow

Create: `extracted/mlflow_tracking.py`

```python
"""
MLflow tracking utilities for product matching pipeline
"""

import mlflow
from mlflow.models import infer_signature
import pandas as pd
from typing import Dict, Any

class MatchingPipelineTracker:
    """
    Centralized MLflow tracking for the entire matching pipeline
    """
    
    def __init__(self, experiment_name: str = "/product-matching"):
        mlflow.set_experiment(experiment_name)
        self.run_id = None
    
    def start_run(self, run_name: str, tags: Dict[str, str] = None):
        """Start a new MLflow run"""
        self.run = mlflow.start_run(run_name=run_name, tags=tags)
        self.run_id = self.run.info.run_id
        return self.run
    
    def log_preprocessing_metrics(
        self,
        total_items: int,
        items_cleaned: int,
        avg_clean_length: float,
        preprocessing_time_sec: float
    ):
        """Log metrics from preprocessing stage"""
        mlflow.log_metrics({
            "preprocessing_total_items": total_items,
            "preprocessing_cleaned": items_cleaned,
            "preprocessing_avg_length": avg_clean_length,
            "preprocessing_time_sec": preprocessing_time_sec
        })
    
    def log_embedding_metrics(
        self,
        embedding_model: str,
        total_embeddings: int,
        embedding_dim: int,
        avg_embedding_time_ms: float,
        batch_size: int
    ):
        """Log metrics from embedding generation"""
        mlflow.log_params({
            "embedding_model": embedding_model,
            "embedding_dim": embedding_dim,
            "embedding_batch_size": batch_size
        })
        mlflow.log_metrics({
            "embedding_total": total_embeddings,
            "embedding_avg_time_ms": avg_embedding_time_ms
        })
    
    def log_retrieval_metrics(
        self,
        search_k: int,
        rerank_k: int,
        avg_retrieval_time_ms: float,
        avg_rerank_time_ms: float,
        recall_at_k: float = None
    ):
        """Log metrics from retrieval + reranking"""
        mlflow.log_params({
            "retrieval_search_k": search_k,
            "retrieval_rerank_k": rerank_k
        })
        mlflow.log_metrics({
            "retrieval_avg_time_ms": avg_retrieval_time_ms,
            "rerank_avg_time_ms": avg_rerank_time_ms
        })
        if recall_at_k is not None:
            mlflow.log_metric(f"recall@{search_k}", recall_at_k)
    
    def log_llm_ensemble_metrics(
        self,
        models: list,
        total_queries: int,
        matched_count: int,
        no_match_count: int,
        total_cost_usd: float,
        avg_latency_ms: float,
        model_specific_metrics: Dict[str, Dict[str, float]] = None
    ):
        """Log metrics from LLM ensemble"""
        mlflow.log_params({
            "llm_models": ",".join(models),
            "llm_ensemble_size": len(models)
        })
        
        mlflow.log_metrics({
            "llm_total_queries": total_queries,
            "llm_matched_count": matched_count,
            "llm_no_match_count": no_match_count,
            "llm_match_rate": matched_count / total_queries if total_queries > 0 else 0,
            "llm_total_cost_usd": total_cost_usd,
            "llm_avg_cost_per_query_usd": total_cost_usd / total_queries if total_queries > 0 else 0,
            "llm_avg_latency_ms": avg_latency_ms
        })
        
        # Log per-model metrics
        if model_specific_metrics:
            for model, metrics in model_specific_metrics.items():
                for metric_name, value in metrics.items():
                    mlflow.log_metric(f"{model}_{metric_name}", value)
    
    def log_final_results(
        self,
        precision: float,
        recall: float,
        f1_score: float,
        total_pipeline_time_sec: float,
        results_df: pd.DataFrame = None,
        results_path: str = None
    ):
        """Log final evaluation metrics and results"""
        mlflow.log_metrics({
            "final_precision": precision,
            "final_recall": recall,
            "final_f1_score": f1_score,
            "total_pipeline_time_sec": total_pipeline_time_sec
        })
        
        # Log results as artifact
        if results_df is not None:
            results_path = results_path or "matching_results.csv"
            results_df.to_csv(results_path, index=False)
            mlflow.log_artifact(results_path)
    
    def end_run(self):
        """End the current MLflow run"""
        mlflow.end_run()


# Example usage in main pipeline
def run_matching_pipeline_with_tracking():
    tracker = MatchingPipelineTracker(experiment_name="/product-matching/fresh-food")
    
    with tracker.start_run(run_name="makro-lotuss-matching-v2", tags={"category": "fresh_food"}):
        # Stage 1: Preprocessing
        tracker.log_preprocessing_metrics(
            total_items=10000,
            items_cleaned=9950,
            avg_clean_length=45.2,
            preprocessing_time_sec=12.5
        )
        
        # Stage 2: Embeddings
        tracker.log_embedding_metrics(
            embedding_model="intfloat/multilingual-e5-small",
            total_embeddings=9950,
            embedding_dim=384,
            avg_embedding_time_ms=15.3,
            batch_size=128
        )
        
        # Stage 3: Retrieval
        tracker.log_retrieval_metrics(
            search_k=20,
            rerank_k=5,
            avg_retrieval_time_ms=8.2,
            avg_rerank_time_ms=45.7,
            recall_at_k=0.92
        )
        
        # Stage 4: LLM Ensemble
        tracker.log_llm_ensemble_metrics(
            models=["gpt4o", "llama70b", "gemini25"],
            total_queries=9950,
            matched_count=1850,
            no_match_count=8100,
            total_cost_usd=245.30,
            avg_latency_ms=1250.5,
            model_specific_metrics={
                "gpt4o": {"accuracy": 0.78, "cost_usd": 95.20},
                "llama70b": {"accuracy": 0.76, "cost_usd": 75.10},
                "gemini25": {"accuracy": 0.80, "cost_usd": 75.00}
            }
        )
        
        # Final results
        tracker.log_final_results(
            precision=0.85,
            recall=0.78,
            f1_score=0.81,
            total_pipeline_time_sec=3600,
            results_path="/dbfs/results/matching_results.csv"
        )
```

---

## 🗄️ Priority 4: Migrate to Databricks Vector Search

### 4. Replace FAISS with Databricks Vector Search

Create: `extracted/vector_search_migration.py`

```python
"""
Migration utilities from FAISS to Databricks Vector Search
"""

from databricks.vector_search.client import VectorSearchClient
from pyspark.sql import functions as F

class VectorSearchManager:
    """
    Manage Databricks Vector Search indexes for product matching
    """
    
    def __init__(self):
        self.vsc = VectorSearchClient()
    
    def create_endpoint(self, endpoint_name: str = "product-matching-endpoint"):
        """Create a Vector Search endpoint"""
        try:
            self.vsc.create_endpoint(name=endpoint_name, endpoint_type="STANDARD")
            print(f"✅ Endpoint '{endpoint_name}' created")
        except Exception as e:
            if "already exists" in str(e):
                print(f"ℹ️  Endpoint '{endpoint_name}' already exists")
            else:
                raise e
    
    def create_delta_sync_index(
        self,
        endpoint_name: str,
        index_name: str,
        source_table_name: str,
        primary_key: str,
        embedding_source_column: str,
        embedding_model_endpoint_name: str = None
    ):
        """
        Create a Delta Sync index that automatically updates when source table changes
        
        Args:
            endpoint_name: Name of the Vector Search endpoint
            index_name: Name of the index (format: catalog.schema.index_name)
            source_table_name: Delta table with embeddings (catalog.schema.table_name)
            primary_key: Column name for unique identifier (e.g., 'item_id')
            embedding_source_column: Column with embeddings (e.g., 'item_desc_embedding')
            embedding_model_endpoint_name: Optional model endpoint for computing embeddings
        """
        self.vsc.create_delta_sync_index(
            endpoint_name=endpoint_name,
            index_name=index_name,
            source_table_name=source_table_name,
            primary_key=primary_key,
            embedding_source_column=embedding_source_column,
            embedding_model_endpoint_name=embedding_model_endpoint_name,
            pipeline_type="TRIGGERED"  # or "CONTINUOUS" for real-time updates
        )
        print(f"✅ Delta Sync index '{index_name}' created")
    
    def similarity_search(
        self,
        index_name: str,
        query_vector: list,
        num_results: int = 10,
        filters: dict = None
    ):
        """
        Perform similarity search
        
        Args:
            index_name: Full index name (catalog.schema.index_name)
            query_vector: Embedding vector (list of floats)
            num_results: Number of results to return
            filters: Optional filters (e.g., {"entity_name": "lotuss"})
        """
        index = self.vsc.get_index(index_name=index_name)
        
        results = index.similarity_search(
            query_vector=query_vector,
            columns=["item_id", "item_desc", "item_desc_cleaned"],
            num_results=num_results,
            filters=filters
        )
        
        return results


# Migration script from FAISS to Vector Search
def migrate_faiss_to_vector_search(
    spark_df,
    endpoint_name: str = "product-matching-endpoint",
    index_name: str = "catalog.schema.item_embeddings_index",
    source_table: str = "dev.t4_aa_items_mapping.stg_item_map_embeddings"
):
    """
    Migrate existing FAISS indexes to Databricks Vector Search
    """
    vsm = VectorSearchManager()
    
    # Step 1: Create endpoint
    vsm.create_endpoint(endpoint_name)
    
    # Step 2: Ensure source table has correct schema
    # Expected columns: item_id, entity_name, item_desc, item_desc_cleaned, item_desc_embedding
    print(f"📊 Source table: {source_table}")
    print(f"   Columns: {spark_df.columns}")
    
    # Step 3: Create Delta Sync index
    vsm.create_delta_sync_index(
        endpoint_name=endpoint_name,
        index_name=index_name,
        source_table_name=source_table,
        primary_key="item_id",
        embedding_source_column="item_desc_embedding"
    )
    
    print(f"✅ Migration complete! Index ready at: {index_name}")
    
    # Step 4: Test query
    print("\n🧪 Testing similarity search...")
    test_query = [0.1] * 384  # Replace with actual embedding
    results = vsm.similarity_search(
        index_name=index_name,
        query_vector=test_query,
        num_results=5,
        filters={"entity_name": "lotuss"}
    )
    print(f"   Found {len(results)} results")
    
    return vsm


# Update retrieve_rerank.py to use Vector Search
def retrieve_then_rerank_vector_search(
    query_text: str,
    query_embedding: list,
    vector_search_manager: VectorSearchManager,
    index_name: str,
    search_k: int = 15,
    rerank_k: int = 5,
    ce=None,  # cross-encoder reranker
    filters: dict = None
):
    """
    Retrieve using Databricks Vector Search, then rerank
    """
    # Step 1: Vector Search retrieval
    results = vector_search_manager.similarity_search(
        index_name=index_name,
        query_vector=query_embedding,
        num_results=search_k,
        filters=filters
    )
    
    # Step 2: Rerank with cross-encoder
    if ce is not None:
        pairs = [(query_text, row["item_desc"]) for row in results["data_array"]]
        rerank_scores = ce.predict(pairs)
        
        # Sort by rerank score
        for i, row in enumerate(results["data_array"]):
            row["rerank_score"] = float(rerank_scores[i])
        
        results["data_array"] = sorted(
            results["data_array"],
            key=lambda x: x["rerank_score"],
            reverse=True
        )[:rerank_k]
    
    return results
```

---

## 📋 Migration Checklist

### Week 1: Security & Gateway Setup
- [ ] Move API keys to Databricks Secrets
- [ ] Create AI Gateway routes for GPT-4o, Llama, Gemini
- [ ] Test `AIGatewayLLMClient` with sample queries
- [ ] Implement PII masking for Thai language
- [ ] Add prompt injection detection

### Week 2: Monitoring & Tracking
- [ ] Set up MLflow experiment for product matching
- [ ] Instrument preprocessing with tracking
- [ ] Add retrieval metrics logging
- [ ] Track LLM costs and latency
- [ ] Create initial monitoring dashboard

### Week 3: Vector Search Migration
- [ ] Create Vector Search endpoint
- [ ] Migrate Makro embeddings to Delta Sync
- [ ] Migrate Lotus embeddings to Delta Sync
- [ ] Update `retrieve_rerank.py` to use Vector Search
- [ ] Benchmark performance (FAISS vs Vector Search)

### Week 4: Testing & Validation
- [ ] End-to-end testing with sample dataset
- [ ] Validate match accuracy (should be ≥78%)
- [ ] Confirm cost tracking is accurate
- [ ] Test checkpoint resume functionality
- [ ] Document any issues/deviations

---

## 🔗 Quick Links

- **Main Analysis:** See `PROJECT_ANALYSIS_AND_APPROACH.md`
- **Databricks Docs:** https://docs.databricks.com/
- **MLflow Guide:** https://mlflow.org/docs/latest/
- **Vector Search:** https://docs.databricks.com/en/generative-ai/vector-search.html

---

## 📞 Need Help?

- **Security Issues:** Contact InfoSec team
- **Databricks Access:** Submit workspace access request
- **API Gateway:** Contact Platform team
- **Code Questions:** Review existing documentation or schedule walkthrough

**Last Updated:** January 12, 2026
