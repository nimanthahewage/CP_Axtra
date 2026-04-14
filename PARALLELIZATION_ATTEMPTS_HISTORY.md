# Parallelization Attempts - Technical History

## Questions Received:

> 1. Was the use of something like **joblib** not feasible to maximize the use of cores available on the driver in parallel?
> 2. Was the use of something like **foreachBatch** in the Spark API not feasible where for each row (product SKU line), Spark would take care of invoking a UDF?

---

## Short Answer:

**Question 1 (joblib):** ❌ **Not attempted** - We focused on Spark-native parallelization instead.

**Question 2 (Spark UDF/foreachBatch):** ✅ **YES, we tried this extensively** - It **FAILED** after multiple attempts over 8+ hours.

---

## Detailed History of Parallelization Attempts

### **Timeline: 13+ hours of optimization attempts**

---

### **Attempt 1: Streaming with foreachBatch (~Hour 3-5)**

**Approach:**
```python
# Streaming approach with micro-batches
df_stream = spark.readStream.table(SOURCE_TABLE)

def process_batch(batch_df, batch_id):
    # Process each batch
    for row in batch_df.collect():
        candidates = retrieve_and_rerank_vectorsearch(...)
        results.append(...)

df_stream.foreachBatch(process_batch).start()
```

**Result:** ❌ **FAILED**
- **Issue:** Still sequential processing within each batch
- **Performance:** 17 items/min (even slower than simple sequential)
- **Root Cause:** foreachBatch doesn't parallelize row-level processing; each batch processed sequentially

---

### **Attempt 2: mapPartitions with Worker-Level Model Loading (~Hour 5-10)**

**Approach:**
```python
# Distribute work across partitions
def process_partition(partition):
    # Initialize models ONCE per partition
    vsc_local = VectorSearchClient()
    ce_local = CrossEncoder('BAAI/bge-reranker-v2-m3')
    
    results = []
    for row in partition:
        candidates = retrieve_and_rerank(row, vsc_local, ce_local)
        results.append(candidates)
    return results

df_source.repartition(20).mapPartitions(process_partition).collect()
```

**Result:** ❌ **FAILED - STUCK FOR 5+ HOURS**
- **Issue 1:** VectorSearchClient initialization hung on workers
- **Issue 2:** 560MB cross-encoder model loading on 20 partitions simultaneously (11GB total)
- **Issue 3:** Only 2 out of 20 tasks showed activity
- **Observation:** Workers couldn't properly initialize VectorSearchClient SDK
- **Action:** Killed job after 5+ hours with 0 items processed

---

### **Attempt 3: Pandas UDF with Broadcast Model (~Hour 10-13)**

**Approach:**
```python
# Broadcast model to avoid repeated downloads
ce_broadcast = spark.sparkContext.broadcast(pickle.dumps(ce))

@pandas_udf(...)
def process_items_parallel(item_ids: pd.Series, ...) -> pd.Series:
    # Load model from broadcast
    ce_local = pickle.loads(ce_broadcast.value)
    vsc_local = VectorSearchClient()
    
    results = []
    for item_id, item_desc, embedding in zip(...):
        candidates = retrieve_and_rerank(...)
        results.append(candidates)
    return pd.Series(results)

df_result = df_source.mapInPandas(process_items_parallel, schema)
```

**Result:** ❌ **FAILED - STUCK FOR 1+ HOUR**
- **Issue 1:** Only 2 out of 100 tasks running
- **Issue 2:** Worker initialization delays (5-10 minutes per worker)
- **Issue 3:** Broadcast model (560MB) caused memory/network bottlenecks
- **Issue 4:** VectorSearchClient still failing to initialize properly on workers
- **Observation:** Spark showed 98 tasks pending, only 2 active
- **Action:** Killed job after 1+ hour with minimal progress

---

### **Why Spark Parallelization Failed:**

#### **Root Cause 1: Vector Search API Architecture**
```
❌ NO batch query endpoint available
✓ Only single-item queries supported

Each API call = 1 item only
→ 98,275 items = 98,275 separate HTTP requests
→ Each request has 300-500ms network latency
→ Parallelization doesn't help when API is sequential
```

#### **Root Cause 2: VectorSearchClient SDK Issues**
```python
# Works fine on driver:
vsc = VectorSearchClient()  ✓ Initializes in 2-3 seconds

# Fails/hangs on workers:
vsc_worker = VectorSearchClient()  ❌ Hangs for minutes or fails

# Hypothesis:
- SDK requires authentication tokens from environment
- Workers don't have proper authentication context
- Workspace-specific client initialization issues
- Connection pooling conflicts across workers
```

#### **Root Cause 3: Cross-Encoder Model Size**
```
Model: BAAI/bge-reranker-v2-m3
Size: 560 MB per instance

With 20 workers:
- Total memory: 560MB × 20 = 11.2 GB
- Current cluster RAM: 32 GB per node
- Model loading time: 30-60 seconds per worker
- Broadcast overhead: Network bottleneck
```

#### **Root Cause 4: Network Latency Dominates**
```
Performance breakdown per item:
├─ Vector Search API:  2.0-2.5 sec (60-75%)
│  ├─ Network latency: 0.3-0.5 sec
│  └─ Query execution: 1.5-2.0 sec
├─ Reranking:          0.5-0.8 sec (15-25%)
└─ Data handling:      0.2-0.3 sec (5-10%)

Bottleneck: API call latency, not CPU
→ More workers = more concurrent API calls
→ BUT: API rate limiting + worker init issues = parallelization fails
```

---

## What About joblib on Driver?

### **Answer: Not Attempted - Here's Why:**

**joblib Approach Would Look Like:**
```python
from joblib import Parallel, delayed

def process_item(item):
    vsc = VectorSearchClient()  # Would need instance per thread
    ce = CrossEncoder(...)       # 560MB per thread
    return retrieve_and_rerank(item, vsc, ce)

# Parallel processing on driver
results = Parallel(n_jobs=8)(
    delayed(process_item)(item) for item in items
)
```

**Why We Didn't Try This:**

1. **VectorSearchClient Thread Safety Unknown**
   - SDK documentation doesn't specify if client is thread-safe
   - Risk of connection conflicts/race conditions
   - Would need 1 client per thread (8 clients = authentication overhead)

2. **Cross-Encoder Memory Constraints**
   - 8 parallel threads × 560MB = 4.5 GB just for models
   - Driver node: 32GB RAM available
   - Other processes + Spark driver overhead = risky

3. **Driver Node Limited Resources**
   - Current cluster: Standard_E4as_v4 (4 vCPU, 32GB RAM)
   - Only 4 CPU cores on driver
   - joblib would max out at 4 parallel tasks
   - Expected speedup: 2-3x (not 10x needed)

4. **API Rate Limiting Concerns**
   - Vector Search endpoint = STANDARD tier
   - Unknown rate limits for concurrent requests
   - Risk of throttling with parallel requests
   - Sequential approach = more predictable

5. **We Had Better Solution: Cluster Upgrade**
   - Recommended: Standard_F16s_v2 (16 vCPU, 12,500 Mbps network)
   - With better cluster: Spark parallelization might work
   - Current cluster too weak for parallel workload
   - joblib on weak driver = minimal benefit

**Hypothetical joblib Performance:**
```
Current sequential: 3.3 sec/item (4 cores, 1 active)
With joblib (4 threads): ~1.0-1.5 sec/item (4 cores, all active)
Expected total time: 27-40 hours (2-3x speedup)

Still slower than:
- Recommended parallel cluster: 8-12 hours (7-10x speedup)
- Higher risk due to unknown thread safety
```

---

## Final Solution: Sequential Processing

### **What Actually Worked:**

```python
# Simple sequential processing on driver
vsc = VectorSearchClient(disable_notice=True)  # Single client instance
ce = CrossEncoder('BAAI/bge-reranker-v2-m3')  # Single model instance

for item in tqdm(items_to_process):
    candidates = retrieve_and_rerank_vectorsearch(
        item_id=item.item_id,
        item_name=item.item_desc,
        item_embedding=item.item_desc_embedding,
        search_k=20,
        rerank_k=10
    )
    # Checkpoint every 1,000 items
    if len(results) % 1000 == 0:
        save_checkpoint(results)
```

**Performance:**
- ✅ Stable: 3.3 seconds per item
- ✅ Predictable: 18.3 items/minute
- ✅ Resumable: Checkpoint every 1,000 items
- ✅ Reliable: 0 failures in 3 hours (2,000 items)

**Why This Works:**
1. No worker initialization overhead
2. Single VectorSearchClient instance (stable connection)
3. Single cross-encoder model (560MB loaded once)
4. Predictable API call rate (no throttling risk)
5. Clean logs (disable_notice=True)
6. Checkpoint recovery (Delta table format)

---

## Recommended Path Forward

### **For Future Parallelization Success:**

#### **Option 1: Upgrade Cluster + Retry Spark Parallelization**

**Requirements:**
```yaml
Cluster: Standard_F16s_v2
vCPU: 16 cores
Memory: 32 GB
Network: 12,500 Mbps (4x faster)
Workers: 5-10 autoscale
```

**Strategy:**
```python
# Larger partitions to reduce initialization overhead
NUM_PARTITIONS = 50  # instead of 100
ITEMS_PER_PARTITION = 2000  # ~98K / 50

# Retry Pandas UDF with better resources
@pandas_udf(...)
def process_batch_optimized(batch: pd.DataFrame) -> pd.DataFrame:
    # Initialize ONCE per partition
    vsc = VectorSearchClient(disable_notice=True)
    ce = load_cross_encoder()
    
    # Process entire batch (2,000 items)
    results = []
    for row in batch.itertuples():
        results.append(retrieve_and_rerank(...))
    
    return pd.DataFrame(results)
```

**Expected Outcome:**
- Better network bandwidth → faster API calls
- More CPU cores → better parallel inference
- Fewer partitions → less initialization overhead
- **Projected: 8-12 hours** (vs 88 hours sequential)

---

#### **Option 2: joblib on Upgraded Driver**

**If Spark parallelization still fails:**
```python
from joblib import Parallel, delayed

# Use driver with more cores
# Cluster: Standard_F16s_v2 driver (16 cores)

def process_item_thread_safe(item, thread_id):
    # Each thread gets own client
    vsc = VectorSearchClient(disable_notice=True)
    ce = load_cross_encoder()  # Cache if possible
    return retrieve_and_rerank(item, vsc, ce)

# Process with 10 parallel threads
results = Parallel(n_jobs=10, backend='threading')(
    delayed(process_item_thread_safe)(item, i % 10) 
    for i, item in enumerate(items)
)
```

**Considerations:**
- ⚠️ Verify VectorSearchClient thread safety
- ⚠️ 10 threads × 560MB = 5.6GB RAM for models
- ⚠️ Monitor API rate limiting
- 📊 Expected: 15-20 hours (5-6x speedup)

---

#### **Option 3: Hybrid Approach**

**Best of both worlds:**
```python
# Use joblib for driver-level parallelism (10 threads)
# Each thread processes batch of items sequentially
# Achieves parallelism without Spark worker issues

def process_batch_sequential(batch_items):
    vsc = VectorSearchClient(disable_notice=True)
    ce = load_cross_encoder()
    return [retrieve_and_rerank(item, vsc, ce) for item in batch_items]

# Split 98K items into 10 batches
batches = np.array_split(items, 10)

# Process batches in parallel
results = Parallel(n_jobs=10)(
    delayed(process_batch_sequential)(batch) 
    for batch in batches
)
```

**Advantages:**
- ✅ No Spark worker initialization issues
- ✅ Simpler to debug and monitor
- ✅ Lower memory overhead (10 clients vs 50-100)
- ✅ More predictable performance
- 📊 Expected: 10-12 hours (7-9x speedup)

---

## Summary Table

| Approach | Attempted? | Result | Time | Why Failed/Not Tried |
|----------|-----------|--------|------|---------------------|
| **Sequential (Current)** | ✅ Yes | ✅ Success | 88 hours | N/A - This works |
| **foreachBatch** | ✅ Yes | ❌ Failed | Still sequential | No row-level parallelism |
| **mapPartitions** | ✅ Yes | ❌ Stuck 5+ hrs | N/A | VectorSearchClient worker init failed |
| **Pandas UDF** | ✅ Yes | ❌ Stuck 1+ hr | N/A | Only 2/100 tasks running |
| **joblib on driver** | ❌ No | - | 27-40 hours (estimated) | Better alternatives available |
| **F16s_v2 + Spark UDF** | 🔄 Recommended | - | 8-12 hours (projected) | Need cluster upgrade first |
| **F16s_v2 + joblib** | 🔄 Alternative | - | 10-12 hours (projected) | Fallback if Spark fails |

---

## Key Takeaways

1. ✅ **We DID try Spark parallelization** (foreachBatch equivalent via mapPartitions & Pandas UDF)
2. ❌ **All attempts failed** due to VectorSearchClient worker initialization issues
3. 🤔 **We didn't try joblib** - focused on Spark-native solutions first
4. 💡 **Current cluster too weak** - Standard_E4as_v4 insufficient for parallel workload
5. 🎯 **Best path forward** - Upgrade to F16s_v2 cluster and retry parallelization

**Bottom Line:**
- **Parallelization IS possible** but requires better infrastructure
- Current approach (sequential) is **optimal for current cluster**
- Upgrade cluster → unlock 7-10x speedup with parallel processing
