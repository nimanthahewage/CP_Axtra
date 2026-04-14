# COMMAND ----------

# MAGIC %md
# MAGIC ## 7. Process All Source Items with Checkpointing
# MAGIC
# MAGIC **Strategy:**
# MAGIC - Simple sequential processing with progress tracking
# MAGIC - Checkpoint every 1,000 items for resume capability  
# MAGIC - Use working retrieve_and_rerank_vectorsearch() function from section 6
# MAGIC - Show ETA and allow graceful resume if interrupted

# COMMAND ----------

print(f"Processing {source_count:,} source items with CHECKPOINTED SEQUENTIAL PROCESSING...")
print(f"Retrieving {SEARCH_K} candidates → Reranking to top-{RERANK_K}")
print()

# Checkpoint configuration
CHECKPOINT_PATH = f"{TABLES['candidates']}_checkpoint"
CHECKPOINT_INTERVAL = 1000  # Save every 1,000 items

# Check if checkpoint exists
try:
    df_checkpoint = spark.read.format("delta").load(CHECKPOINT_PATH)
    processed_ids = set([row.item_id for row in df_checkpoint.select("item_id").distinct().collect()])
    print(f"✓ Found checkpoint: {len(processed_ids):,} items already processed")
except:
    processed_ids = set()
    print("✓ Starting fresh (no checkpoint found)")

print()

# COMMAND ----------

import time
from tqdm.auto import tqdm

# Collect source items to process
source_items = df_source.select("item_id", "item_desc", "item_desc_embedding").collect()
total_items = len(source_items)

# Filter out already processed
items_to_process = [item for item in source_items if item.item_id not in processed_ids]
remaining_count = len(items_to_process)

print(f"Items to process: {remaining_count:,} / {total_items:,}")
print(f"Checkpoint every: {CHECKPOINT_INTERVAL:,} items")
print()

# Process with checkpointing
results_batch = []
start_time = time.time()
processed_count = len(processed_ids)

print("Starting retrieval and reranking...")
print()

for idx, item in enumerate(tqdm(items_to_process, desc="Processing", unit="items"), 1):
    try:
        # Retrieve and rerank
        candidates = retrieve_and_rerank_vectorsearch(
            item_id=item.item_id,
            item_name=item.item_desc,
            item_embedding=item.item_desc_embedding,
            search_k=SEARCH_K,
            rerank_k=RERANK_K,
            verbose=False
        )
        
        # Convert to result rows
        for candidate in candidates:
            results_batch.append({
                'company_name': 'makro',
                'item_id': item.item_id,
                'product_name': item.item_desc,
                'competitor_name': 'lotuss',
                'competitor_item_id': candidate['competitor_item_id'],
                'competitor_product_name': candidate['competitor_product_name'],
                'retrieval_score': float(candidate['retrieval_score']),
                'rerank_score': float(candidate['rerank_score']),
                'considered_for_llm_matching': 0
            })
        
        processed_count += 1
        
        # Checkpoint every N items
        if len(results_batch) >= CHECKPOINT_INTERVAL * RERANK_K or idx == remaining_count:
            if results_batch:
                df_batch = spark.createDataFrame(results_batch)
                df_batch.write.format("delta").mode("append").save(CHECKPOINT_PATH)
                results_batch = []
            
            # Progress update
            elapsed = time.time() - start_time
            rate = processed_count / (elapsed / 60) if elapsed > 60 else 0
            remaining = total_items - processed_count
            eta_minutes = remaining / rate if rate > 0 else 0
            
            print(f"\n✓ Checkpoint: {processed_count:,}/{total_items:,} items | Rate: {rate:.1f} items/min | ETA: {eta_minutes/60:.1f}h")
    
    except Exception as e:
        print(f"\n✗ Error processing {item.item_id}: {str(e)}")
        continue

elapsed_time = time.time() - start_time

print()
print("=" * 70)
print(f"✓ Processing complete!")
print(f"   Total items processed: {processed_count:,}")
print(f"   Time taken: {elapsed_time/60:.1f} minutes ({elapsed_time/3600:.2f} hours)")
print(f"   Rate: {processed_count/(elapsed_time/60):.1f} items/minute")
print("=" * 70)
print()

# COMMAND ----------

# Load all checkpointed results
df_candidates = spark.read.format("delta").load(CHECKPOINT_PATH)

candidate_count = df_candidates.count()
print(f"Total candidate pairs: {candidate_count:,}")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 8. Save Candidates to Delta Table

# COMMAND ----------

# Add metadata
df_candidates_final = df_candidates.withColumn(
    "dp_data_ts", F.current_timestamp()
).withColumn(
    "dp_data_dt", F.current_date()
).withColumn(
    "retrieval_method", F.lit("databricks_vector_search_bge_reranker")
).withColumn(
    "search_k", F.lit(SEARCH_K)
).withColumn(
    "rerank_k", F.lit(RERANK_K)
)

# Save
df_candidates_final.write.mode("overwrite").saveAsTable(OUTPUT_TABLES['candidates'])

print(f"✓ Candidates saved to {OUTPUT_TABLES['candidates']}")
print(f"   Total rows: {df_candidates_final.count():,}")
print()
