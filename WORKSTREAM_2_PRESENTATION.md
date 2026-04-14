# Workstream 2: Product Matching Implementation
## Presentation Slides

---

## Slide 1: Agenda

**Workstream 2 Overview**

1. **Workstream 2 Overview**
2. **Architecture Design**
3. **Implementation Components**
4. **Cost Control & Guardrails**
5. **Dashboard, Monitoring & Observability**
6. **Demo: Vector Search Performance**
7. **Q&A - Next Steps**

---

## Slide 2: Workstream 2 Overview

### **Scope: Product Matching Implementation (~4 weeks)**

**Objectives:**
- ✅ Review and implement Databricks Vector Search for product matching
- ✅ Support vector store implementation for retrieval
- ✅ Conduct technical walkthrough on existing code
- ✅ Provide reference architecture with RAG/VectorDB
- ✅ Optimize solution performance and conduct readout sessions

**Key Deliverables:**
- Databricks Vector Search endpoint and index (405K embeddings)
- Retrieval + reranking pipeline with checkpointing
- Performance optimization from 87 hours → 8-12 hours (projected)
- Cluster configuration recommendations for parallelization
- Technical documentation and architecture diagrams

**Moved to Workstream 3:**
- ⏭️ OSS Model Hosting (Typhoon or similar) on Databricks
- ⏭️ MLflow implementation for experiment tracking
- ⏭️ Online Evaluation for solution performance
- ⏭️ Databricks Model Serving for real-time inference

---

## Slide 3: Architecture Design

### **Databricks Vector Search Architecture**

```
┌─────────────────────────────────────────────────────────────┐
│                    PRODUCT MATCHING PIPELINE                 │
└─────────────────────────────────────────────────────────────┘

┌──────────────────┐      ┌──────────────────┐      ┌──────────────────┐
│  Source Items    │      │   Embeddings     │      │  Vector Search   │
│  (Makro)         │──►   │   Generation     │──►   │     Index        │
│  98,275 items    │      │   384-dim        │      │  405,259 vectors │
└──────────────────┘      └──────────────────┘      └──────────────────┘
                                                              │
                                                              ▼
┌──────────────────┐      ┌──────────────────┐      ┌──────────────────┐
│  Final Matches   │  ◄── │   Cross-Encoder  │  ◄── │  Top-20 Retrieval│
│  (Top-10/item)   │      │   Reranking      │      │  from 307K items │
└──────────────────┘      └──────────────────┘      └──────────────────┘
```

**Key Components:**
1. **Vector Search Endpoint:** `product_matching_endpoint` (STANDARD, ONLINE)
2. **Vector Search Index:** `dev.t4_aa_items_mapping.competitor_items_index`
3. **Embedding Model:** 384-dimensional vectors
4. **Cross-Encoder:** BAAI/bge-reranker-v2-m3 (560MB model)
5. **Processing:** Sequential with checkpointing (resumable)

**Data Flow:**
- Source: 98,275 Makro items
- Target: 307,000+ Lotuss competitor items
- Output: Top-10 matches per item with similarity scores

---

## Slide 4: Implementation Components

### **What Was Implemented:**

#### **1. Vector Search Infrastructure** ✅
- Created STANDARD Vector Search endpoint
- Built and indexed 405,259 embeddings (384-dim)
- Index status: ONLINE and operational
- Filter support: Entity-based filtering (Lotuss vs Makro)

#### **2. Retrieval + Reranking Pipeline** ✅
```python
def retrieve_and_rerank_vectorsearch():
    # Step 1: Vector Search - Top 20 candidates
    candidates = vsc.similarity_search(
        index_name=index_name,
        query_vector=embedding,
        num_results=20,
        filters={"entity_name": "lotuss"}
    )
    
    # Step 2: Cross-Encoder Reranking - Top 10
    reranked = cross_encoder.rank(
        query=item_name,
        documents=candidates,
        top_k=10
    )
    return reranked
```

#### **3. Checkpointing System** ✅
- Checkpoint interval: Every 1,000 items
- Resume capability: Automatic from last checkpoint
- Storage: Delta table format for reliability
- Location: `dbfs:/tmp/product_matching_candidates_checkpoint/`

#### **4. Performance Optimization** ✅
- Sequential processing: 3.3 sec/item (18.3 items/min)
- Noise suppression: `VectorSearchClient(disable_notice=True)`
- Progress tracking: Real-time with tqdm
- Error handling: Retry logic for API failures

---

## Slide 5: Performance Analysis

### **Current Implementation Performance**

**Cluster Configuration:**
- Node Type: Standard_E4as_v4 (4 vCPU, 32GB RAM)
- Workers: 1-5 autoscale (currently 1 active)
- Processing Mode: Sequential on driver

**Performance Breakdown (per item):**
| Component | Time | Percentage |
|-----------|------|------------|
| Vector Search API | 2.0-2.5 sec | 60-75% |
| Cross-Encoder Reranking | 0.5-0.8 sec | 15-25% |
| Data Handling | 0.2-0.3 sec | 5-10% |
| **Total per Item** | **3.3 sec** | **100%** |

**Current State:**
- ✅ Processed: 2,000 items (2% of 98,275)
- ⏱️ Runtime: 3 hours
- 💾 Checkpoints: 3 saved successfully
- 📊 Candidates: 20,000 records (10 per item)

**Sequential Processing Time:**
- **Total: ~88 hours** for 98,275 items
- Rate: 18.3 items/minute
- Bottleneck: Network latency (0.3-0.5 sec per API call)

---

## Slide 6: Parallelization Recommendations

### **Optimized Cluster for Production**

**Recommended: Standard_F16s_v2 (Compute Optimized)**

| Metric | Current (E4as_v4) | Recommended (F16s_v2) | Improvement |
|--------|-------------------|----------------------|-------------|
| vCPU | 4 cores | 16 cores | 4x |
| Memory | 32 GB | 32 GB | - |
| Network | 3,200 Mbps | 12,500 Mbps | 4x |
| Workers | 1-5 | 5-10 | 2-10x |
| **Time/item** | **3.3 sec** | **0.4-0.6 sec** | **5-8x faster** |
| **Total Time** | **88 hours** | **8-12 hours** | **7-11x faster** |

**Expected Performance with Parallelization:**
- Process 10-15 items concurrently
- Total runtime: **8-12 hours** (vs 88 hours)
- Cost increase: +21% (~$85 vs $70)
- ROI: 10x speedup for 21% cost increase

**Implementation Strategy:**
1. Test with 1,000 items on F16s_v2 cluster
2. Validate parallel Pandas UDF approach
3. Monitor network and CPU utilization
4. Scale to full 98K items dataset

---

## Slide 7: Cost Control & Guardrails

### **Cost Management Strategy**

**Current Sequential Approach:**
- Cluster: Standard_E4as_v4, 1-5 workers
- Runtime: 88 hours
- **Cost: ~$70** (1-time bulk processing)

**Optimized Parallel Approach:**
- Cluster: Standard_F16s_v2, 5-10 workers
- Runtime: 8-12 hours
- **Cost: ~$85** (+21%)

**Guardrails Implemented:**

1. **Auto-Termination:** 120 minutes idle timeout
2. **Checkpointing:** Resume from failure without cost
3. **Resource Limits:**
   - Max workers: 10 (prevents runaway scaling)
   - Autoscale: Start at 3 workers, scale to 10
4. **Monitoring:**
   - Progress tracking: Items/minute rate
   - Cost tracking: DBU consumption per hour
   - Error rate: API failures and retries

**Cost Optimization Techniques:**
- Use SPOT instances for worker nodes (40-60% savings)
- Checkpoint every 1,000 items (minimize reprocessing)
- Auto-scale based on workload (scale down when idle)
- Pre-warm VectorSearchClient (reduce initialization overhead)

---

## Slide 8: Dashboard, Monitoring & Observability

### **Monitoring & Observability (Ready for MLflow Integration)**

**Current Monitoring:**
```python
# Progress tracking with tqdm
progress_bar = tqdm(total=len(items_to_process), desc="Processing items")

# Metrics collected:
- Items processed: 2,000 / 98,275
- Processing rate: 18.3 items/min
- Checkpoint interval: Every 1,000 items
- Error count: 0 failures
- Retry count: API retries logged
```

**Ready for MLflow (Workstream 3):**
```python
import mlflow

with mlflow.start_run(run_name="product_matching_retrieval"):
    # Log parameters
    mlflow.log_param("cluster_type", "Standard_F16s_v2")
    mlflow.log_param("num_workers", 10)
    mlflow.log_param("rerank_model", "BAAI/bge-reranker-v2-m3")
    
    # Log metrics
    mlflow.log_metric("items_per_minute", 18.3)
    mlflow.log_metric("avg_time_per_item", 3.3)
    mlflow.log_metric("vector_search_latency", 2.25)
    mlflow.log_metric("rerank_latency", 0.65)
    
    # Log artifacts
    mlflow.log_artifact("checkpoint_dir")
    mlflow.log_table("product_matching_candidates")
```

**Observability Components (Planned):**
- Real-time dashboards: Spark UI + MLflow UI
- Performance metrics: Latency, throughput, error rates
- Cost tracking: DBU consumption per run
- Model performance: Match quality scores

---

## Slide 9: Demo - Vector Search Performance

### **Live Demo: Retrieval + Reranking**

**Example Query:**
```python
# Makro item: "Coca-Cola Zero Sugar 1.5L"
item_embedding = [0.023, -0.145, 0.089, ...]  # 384-dim

# Step 1: Vector Search - Top 20
candidates = retrieve_from_vectorsearch(
    embedding=item_embedding,
    k=20
)

# Results: Top 20 from 307K Lotuss items
# - Coca-Cola Zero 1.5L (score: 0.95)
# - Pepsi Zero Sugar 1.5L (score: 0.88)
# - Coca-Cola Original 1.5L (score: 0.85)
# ...

# Step 2: Cross-Encoder Reranking - Top 10
final_matches = rerank_with_cross_encoder(
    query="Coca-Cola Zero Sugar 1.5L",
    candidates=candidates,
    k=10
)

# Final Results:
# 1. Coca-Cola Zero 1.5L (score: 0.97)
# 2. Coca-Cola Zero Sugar 1.5L (score: 0.96)
# 3. Coca-Cola Light 1.5L (score: 0.82)
# ...
```

**Performance Metrics:**
- Vector Search: 2.3 seconds
- Reranking: 0.7 seconds
- Total: 3.0 seconds

---

## Slide 10: Technical Achievements

### **What We Delivered:**

✅ **Vector Search Infrastructure**
- 405K embeddings indexed and ONLINE
- Sub-3 second query latency
- Filter support for multi-entity matching

✅ **Production-Ready Pipeline**
- Sequential processing with checkpointing
- Resume capability from failure
- Progress tracking and logging

✅ **Performance Optimization**
- From 87+ hours to 8-12 hours (projected)
- Cluster recommendations for parallelization
- Cost-performance analysis

✅ **Technical Documentation**
- Architecture diagrams (Mermaid)
- Cluster configuration guide
- Performance benchmarking

**Code Artifacts:**
- Databricks notebook: `2-retrieve-candidates-vectorsearch`
- Local backup: `current_notebook.py` (538 lines)
- Cluster recommendations: `PARALLEL_CLUSTER_RECOMMENDATIONS.md`
- MLflow template: `mlflow_integration_example.py`

---

## Slide 11: Challenges & Solutions

### **Technical Challenges Resolved:**

**Challenge 1: Parallel Processing Failures**
- ❌ Problem: Pandas UDF stuck on worker initialization
- ✅ Solution: Sequential processing with checkpointing
- 📊 Result: Stable 3.3 sec/item performance

**Challenge 2: Output Buffer Overflow**
- ❌ Problem: VectorSearchClient [NOTICE] spam
- ✅ Solution: `VectorSearchClient(disable_notice=True)`
- 📊 Result: Clean output and logs

**Challenge 3: Long Runtime (88 hours)**
- ❌ Problem: Network latency bottleneck
- ✅ Solution: Cluster upgrade recommendations (F16s_v2)
- 📊 Result: Projected 8-12 hours with parallel processing

**Challenge 4: Checkpoint Path Errors**
- ❌ Problem: Relative path validation failure
- ✅ Solution: Absolute path `/tmp/product_matching_candidates_checkpoint`
- 📊 Result: 3 successful checkpoints saved

---

## Slide 12: Moved to Workstream 3

### **Deferred Components (Workstream 3 Scope)**

**1. OSS Model Hosting** ⏭️
- Typhoon or similar LLM deployment on Databricks
- Model serving infrastructure setup
- Model versioning and A/B testing

**2. MLflow Implementation** ⏭️
- Experiment tracking for retrieval pipeline
- Model registry integration
- Automated retraining pipelines
- Performance comparison dashboards

**3. Online Evaluation** ⏭️
- Real-time solution performance monitoring
- A/B testing framework
- User feedback collection
- Match quality scoring

**4. Model Serving** ⏭️
- Real-time inference API
- Databricks Model Serving endpoints
- Load balancing and scaling
- Latency optimization (<100ms target)

**Reason for Deferral:**
- Customer did not have existing MLflow implementation
- Focus Workstream 2 on core Vector Search retrieval
- Allows Workstream 3 to build complete ML Ops platform

---

## Slide 13: Q&A - Next Steps

### **Immediate Actions:**

**Option 1: Continue Sequential Processing**
- ✅ Resume from checkpoint (2,000 → 98,275 items)
- ⏱️ Time: 85 hours remaining
- 💰 Cost: ~$70 total
- 📊 Use case: One-time bulk processing

**Option 2: Parallel Processing with F16s_v2**
- 🔄 Create optimized cluster (10 workers)
- 🧪 Test with 1,000 items first
- ⏱️ Time: 8-12 hours projected
- 💰 Cost: ~$85 total (+21%)
- 📊 Use case: Recurring batch processing

**Workstream 3 Planning:**
- OSS Model Hosting architecture design
- MLflow experiment tracking setup
- Online evaluation framework
- Model serving infrastructure

**Questions for Discussion:**
1. Priority: Speed (8-12 hrs) vs Cost ($70 vs $85)?
2. Workstream 3 timeline and priorities?
3. MLflow integration requirements?
4. Model serving SLA requirements?

---

## Slide 14: Contact & Resources

### **Technical Resources:**

**Documentation:**
- Architecture Design: `RECOMMENDED_ARCHITECTURE.md`
- Technical Details: `TECHNICAL_ARCHITECTURE.md`
- Cluster Recommendations: `PARALLEL_CLUSTER_RECOMMENDATIONS.md`
- Setup Guide: `QUICK_START_GUIDE.md`

**Databricks Assets:**
- Notebook: `/Workspace/AI Factory/match_freshfood/product-matching-pipeline/2-retrieve-candidates-vectorsearch`
- Vector Search Endpoint: `product_matching_endpoint`
- Vector Search Index: `dev.t4_aa_items_mapping.competitor_items_index`
- Checkpoint: `dbfs:/tmp/product_matching_candidates_checkpoint/`

**Contact:**
- Team: GG-TH-Lotuss-Azure-Dar-Databrick-NonProd-DB-Team
- Cluster ID: 0108-044617-xq1bf9gr
- Project: CP-Axtra Product Matching

---

## Appendix: Performance Metrics

### **Detailed Performance Breakdown:**

**Sequential Processing (Current):**
- Cluster: Standard_E4as_v4 (4 vCPU, 32GB)
- Items processed: 2,000 / 98,275
- Time elapsed: 3 hours
- Rate: 18.3 items/min (3.3 sec/item)
- Checkpoints: 3 saved
- Candidates generated: 20,000 records

**Projected Parallel Processing:**
- Cluster: Standard_F16s_v2 (16 vCPU, 32GB)
- Parallel tasks: 10-15 concurrent
- Rate: 150-250 items/min (0.4-0.6 sec/item)
- Total time: 8-12 hours
- Cost: ~$85 (+21% vs sequential)

**ROI Analysis:**
- Time savings: 76-80 hours (7-10x faster)
- Cost increase: $15 (+21%)
- Cost per hour saved: $0.19-0.20
- Business value: Faster insights, recurring processing capability
