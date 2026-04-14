# Cluster Configuration Recommendations for Parallel Vector Search + Reranking

## Current Setup Performance Baseline

**Current Configuration:**
- Node Type: `Standard_E4as_v4`
- vCPUs: 4
- Memory: 32 GB
- Workers: 1-5 autoscale
- Processing: Sequential on driver
- Speed: **3.3 seconds per item** (18.3 items/min)

**Time Breakdown:**
- Vector Search API call: 2.0-2.5 sec (60-75%)
  - Network latency: 0.3-0.5 sec
  - Query 307K vectors: 1.5-2.0 sec
- Cross-encoder reranking: 0.5-0.8 sec (15-25%)
- Data handling: 0.2-0.3 sec (5-10%)

**Total time for 98,275 items: ~88 hours**

---

## Recommended Cluster Configurations for Parallelization

### Option 1: **High CPU + Network Optimized (RECOMMENDED)**

**Node Type: `Standard_F16s_v2` (Compute Optimized)**

**Specifications:**
- vCPUs: 16 cores
- Memory: 32 GB
- Network: Up to 12,500 Mbps (4x current)
- Premium Storage: Yes
- Cost: ~$0.77/hour per node

**Why This Works:**
- ✅ **4x more CPU cores** → Run 10-15 parallel Vector Search + reranking tasks
- ✅ **4x better network throughput** → Reduce Vector Search API latency from 0.3-0.5s to 0.1-0.2s
- ✅ **Optimized for CPU-intensive workloads** → Faster cross-encoder inference
- ✅ **Same memory (32GB)** → Sufficient for model loading

**Expected Performance:**
- **Parallel workers:** 10-15 concurrent tasks
- **Time per item (parallel):** ~0.4-0.6 seconds
- **Total time for 98K items:** ~8-12 hours (7-10x speedup)

**Recommended Configuration:**
```json
{
  "cluster_name": "product_matching_parallel_optimized",
  "spark_version": "17.3.x-scala2.13",
  "node_type_id": "Standard_F16s_v2",
  "driver_node_type_id": "Standard_F16s_v2",
  "autoscale": {
    "min_workers": 3,
    "max_workers": 10
  },
  "spark_conf": {
    "spark.databricks.delta.optimizeWrite.enabled": "true",
    "spark.databricks.delta.autoCompact.enabled": "true",
    "spark.sql.adaptive.enabled": "true",
    "spark.sql.adaptive.coalescePartitions.enabled": "true"
  }
}
```

---

### Option 2: **Balanced CPU + Memory (GOOD ALTERNATIVE)**

**Node Type: `Standard_E16ads_v5` (Memory + Compute Optimized)**

**Specifications:**
- vCPUs: 16 cores
- Memory: 128 GB
- Network: Up to 12,500 Mbps
- Local SSD: Yes
- Cost: ~$1.10/hour per node

**Why This Works:**
- ✅ **16 CPU cores** → Same parallelism as Option 1
- ✅ **4x more memory (128GB)** → Can cache more data, run more concurrent tasks
- ✅ **High network throughput** → Low latency for Vector Search API
- ✅ **Local SSD** → Faster checkpoint writes

**Expected Performance:**
- **Parallel workers:** 15-20 concurrent tasks (more memory = more tasks)
- **Time per item (parallel):** ~0.3-0.5 seconds
- **Total time for 98K items:** ~6-10 hours (8-12x speedup)

**Best For:**
- When you want maximum parallelization
- If you plan to cache embeddings in memory
- When running multiple experiments simultaneously

---

### Option 3: **Maximum Parallelization (EXPENSIVE BUT FASTEST)**

**Node Type: `Standard_F32s_v2` or `Standard_E32ads_v5`**

**Specifications:**
- vCPUs: 32 cores
- Memory: 64-256 GB
- Network: Up to 16,000 Mbps
- Cost: ~$1.50-2.20/hour per node

**Why This Works:**
- ✅ **32 CPU cores** → Run 25-30 parallel tasks
- ✅ **Maximum network bandwidth** → Minimize Vector Search latency
- ✅ **Can process entire dataset in parallel**

**Expected Performance:**
- **Parallel workers:** 25-30 concurrent tasks
- **Time per item (parallel):** ~0.2-0.3 seconds
- **Total time for 98K items:** ~3-5 hours (15-20x speedup)

**Trade-off:**
- 💰 **2-3x higher cost** than Option 1
- ⚡ **Fastest possible processing** (3-5 hours vs 88 hours)

---

## Parallelization Code Strategy

### Key Changes for Parallel Processing:

**1. Use Pandas UDF with Resource Management:**
```python
# Optimize partition size
NUM_PARTITIONS = num_workers * cores_per_worker  # e.g., 10 workers × 16 cores = 160
df_source_repartitioned = df_source.repartition(NUM_PARTITIONS)

# Configure worker resources
spark.conf.set("spark.task.cpus", "1")  # 1 CPU per task
spark.conf.set("spark.executor.memory", "8g")  # 8GB per executor
spark.conf.set("spark.executor.cores", "4")  # 4 cores per executor
```

**2. Initialize VectorSearchClient per Task (not per row):**
```python
@pandas_udf(...)
def process_items_parallel_optimized(item_ids: pd.Series, ...) -> pd.Series:
    # Initialize ONCE per batch
    vsc_local = VectorSearchClient(disable_notice=True)
    ce_local = pickle.loads(ce_broadcast.value)
    
    results = []
    for item_id, item_desc, embedding in zip(...):
        # Process items in batch
        ...
    return pd.Series(results)
```

**3. Optimize Network Requests:**
```python
# Use connection pooling
from requests.adapters import HTTPAdapter
from requests.packages.urllib3.util.retry import Retry

session = requests.Session()
retry = Retry(total=3, backoff_factor=0.1)
adapter = HTTPAdapter(max_retries=retry, pool_connections=20, pool_maxsize=20)
session.mount('https://', adapter)
```

---

## Cost-Benefit Analysis

### Current Sequential Approach:
- **Cluster:** Standard_E4as_v4, 1-5 workers
- **Time:** 88 hours
- **Cost:** ~88 hours × $0.40/hour × 2 nodes = **~$70**

### Option 1 (F16s_v2, 10 workers):
- **Time:** 8-12 hours
- **Cost:** ~10 hours × $0.77/hour × 11 nodes = **~$85**
- **Speedup:** 7-10x
- **Cost increase:** +21%

### Option 2 (E16ads_v5, 10 workers):
- **Time:** 6-10 hours
- **Cost:** ~8 hours × $1.10/hour × 11 nodes = **~$97**
- **Speedup:** 8-12x
- **Cost increase:** +39%

### Option 3 (F32s_v2, 5 workers):
- **Time:** 3-5 hours
- **Cost:** ~4 hours × $1.50/hour × 6 nodes = **~$36**
- **Speedup:** 15-20x
- **Cost DECREASE:** -49% (faster = less runtime)

---

## Implementation Recommendations

### Phase 1: Test with Small Sample
1. Create cluster with **Standard_F16s_v2** (Option 1)
2. Process 1,000 items with parallel code
3. Measure actual speedup and identify bottlenecks
4. Adjust partition size and worker count

### Phase 2: Optimize Based on Results
- If network is still bottleneck → Use F32s_v2 for more bandwidth
- If memory is bottleneck → Use E16ads_v5 for more RAM
- If working well → Scale to full 98K items

### Phase 3: Production Run
- Use proven configuration from Phase 1-2
- Monitor with MLflow metrics
- Set up auto-scaling based on workload

---

## Critical Success Factors

**For parallelization to work better than current 3.3 sec/item:**

1. ✅ **Network throughput:** Need ≥12,500 Mbps to handle concurrent Vector Search API calls
2. ✅ **CPU cores:** Need ≥16 cores to run 10+ parallel tasks
3. ✅ **Worker initialization:** VectorSearchClient must initialize successfully on workers
4. ✅ **Memory per task:** Need ≥2GB per task for model inference
5. ✅ **Partition sizing:** ~100-200 items per partition optimal

**Risk Mitigation:**
- Test with 100 items first
- Monitor Spark UI for task failures
- Check network metrics in Azure Portal
- Use checkpointing even in parallel mode

---

## Quick Start Command

```bash
# Create optimized cluster for parallel processing
databricks clusters create --json '{
  "cluster_name": "product_matching_parallel_f16s",
  "spark_version": "17.3.x-scala2.13",
  "node_type_id": "Standard_F16s_v2",
  "driver_node_type_id": "Standard_F16s_v2",
  "num_workers": 10,
  "autoscale": {
    "min_workers": 5,
    "max_workers": 10
  },
  "spark_conf": {
    "spark.databricks.delta.optimizeWrite.enabled": "true",
    "spark.sql.adaptive.enabled": "true"
  },
  "autotermination_minutes": 120
}'
```

---

## Final Recommendation

**🎯 START WITH: Standard_F16s_v2 with 5-10 workers**

**Why:**
- ✅ Best price/performance ratio
- ✅ 4x network improvement
- ✅ 7-10x speedup expected
- ✅ Only 21% cost increase
- ✅ Lower risk than larger nodes

**Expected Outcome:**
- Process 98,275 items in **8-12 hours** instead of 88 hours
- Per-item time: **0.4-0.6 seconds** instead of 3.3 seconds
- Total cost: ~$85 instead of $70 (minimal increase for 10x speed)

**Next Steps:**
1. Create cluster with Standard_F16s_v2
2. Test parallel code on 1,000 items
3. Measure actual speedup
4. Scale to full dataset if successful
