# Databricks notebook source
# MAGIC %md
# MAGIC # 2. Retrieve Candidates - Product Matching Pipeline (Databricks Vector Search)
# MAGIC 
# MAGIC **Purpose:** Use Databricks Vector Search + cross-encoder reranking to find top candidate matches
# MAGIC 
# MAGIC ## What This Notebook Does:
# MAGIC 1. Create Databricks Vector Search endpoint (if not exists)
# MAGIC 2. Create/sync vector search index on embeddings table
# MAGIC 3. For each source item, retrieve top-k candidates using vector search
# MAGIC 4. Rerank candidates using cross-encoder (`BAAI/bge-reranker-v2-m3`)
# MAGIC 5. Save candidate matches to Delta table for LLM matching
# MAGIC 
# MAGIC ## Advantages over FAISS:
# MAGIC - **Scalable**: Handles millions of vectors seamlessly
# MAGIC - **Auto-sync**: Automatically updates when embeddings table changes
# MAGIC - **No rebuilds**: Incremental updates without downtime
# MAGIC - **Managed**: No memory constraints on driver node
# MAGIC 
# MAGIC ## Dependencies:
# MAGIC - `0-setup-and-config` - Configuration
# MAGIC - `1-clean-and-embed` - Must run first to generate embeddings

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Setup

# COMMAND ----------

# Run configuration notebook
%run ./0-setup-and-config

# COMMAND ----------

# Install packages using %pip (recommended for Databricks)
%pip install databricks-vectorsearch sentence-transformers --quiet

# COMMAND ----------

# Restart Python to load the newly installed packages
dbutils.library.restartPython()

# COMMAND ----------

# After restart, re-run config to reload variables
%run ./0-setup-and-config

# COMMAND ----------

# Import Vector Search libraries
from databricks.vector_search.client import VectorSearchClient
from pyspark.sql import functions as F
import time

print("✅ Setup complete - Ready for Databricks Vector Search")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Vector Search Configuration

# COMMAND ----------

# Vector Search Configuration
VECTOR_SEARCH_ENDPOINT_NAME = "product_matching_endpoint"
VECTOR_INDEX_NAME = f"{DATABASE}.competitor_items_index"

# Retrieval parameters
SEARCH_K = 20  # Number of candidates to retrieve from vector search
RERANK_K = 10  # Number of final candidates after reranking

print("Vector Search Configuration:")
print(f"  Endpoint: {VECTOR_SEARCH_ENDPOINT_NAME}")
print(f"  Index: {VECTOR_INDEX_NAME}")
print(f"  Embeddings table: {TABLES['embeddings']}")
print(f"  Retrieval: top-{SEARCH_K} → rerank to top-{RERANK_K}")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Create Vector Search Endpoint

# COMMAND ----------

vsc = VectorSearchClient()

# Check if endpoint exists, create if not
try:
    endpoint = vsc.get_endpoint(name=VECTOR_SEARCH_ENDPOINT_NAME)
    print(f"✅ Vector Search endpoint already exists: {VECTOR_SEARCH_ENDPOINT_NAME}")
    print(f"   Status: {endpoint.get('endpoint_status', {}).get('state', 'UNKNOWN')}")
except Exception as e:
    print(f"Creating Vector Search endpoint: {VECTOR_SEARCH_ENDPOINT_NAME}")
    vsc.create_endpoint(
        name=VECTOR_SEARCH_ENDPOINT_NAME,
        endpoint_type="STANDARD"
    )
    print(f"✅ Vector Search endpoint created: {VECTOR_SEARCH_ENDPOINT_NAME}")
    print("   Waiting for endpoint to be ready...")
    
    # Wait for endpoint to be ready
    for i in range(60):  # Wait up to 10 minutes
        try:
            endpoint = vsc.get_endpoint(name=VECTOR_SEARCH_ENDPOINT_NAME)
            state = endpoint.get('endpoint_status', {}).get('state', 'UNKNOWN')
            if state == 'ONLINE':
                print(f"✅ Endpoint is ONLINE")
                break
            print(f"   Status: {state} (waiting...)")
            time.sleep(10)
        except:
            time.sleep(10)

print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Create Vector Search Index on Competitor Items

# COMMAND ----------

# Enable Change Data Feed if not already enabled (required for delta sync)
spark.sql(f"""
ALTER TABLE {TABLES['embeddings']}
SET TBLPROPERTIES (delta.enableChangeDataFeed = true)
""")
print(f"✅ Change Data Feed enabled on {TABLES['embeddings']}")
print()

# COMMAND ----------

# Get embeddings table
embeddings_table = TABLES['embeddings']

print(f"Creating/checking Vector Search index...")
print(f"  Index name: {VECTOR_INDEX_NAME}")
print(f"  Source table: {embeddings_table}")
print()

# Try to get existing index
try:
    index = vsc.get_index(endpoint_name=VECTOR_SEARCH_ENDPOINT_NAME, index_name=VECTOR_INDEX_NAME)
    print(f"✅ Vector Search index already exists: {VECTOR_INDEX_NAME}")
    
    # Check index status
    index_details = index.describe()
    status = index_details.get('status', {})
    print(f"   Status: {status.get('detailed_state', 'UNKNOWN')}")
    
    # Sync the index to get latest data
    if status.get('ready', False):
        print("   Syncing index with latest embeddings...")
        index.sync()
        print("✅ Index sync triggered")
    else:
        print("   Index is not ready yet - still indexing...")
    
except Exception as e:
    error_msg = str(e)
    
    # Check if it's a "not found" error (expected when creating for first time)
    if any(phrase in error_msg.lower() for phrase in ["does not exist", "not found", "resource_does_not_exist", "cannot find"]):
        print(f"Index does not exist - creating new index...")
        print(f"   Source table: {embeddings_table}")
        print(f"   Embedding column: item_desc_embedding (384 dimensions)")
        print(f"   Primary key: item_id")
        print()
        
        try:
            # Create the index
            index = vsc.create_delta_sync_index(
                endpoint_name=VECTOR_SEARCH_ENDPOINT_NAME,
                index_name=VECTOR_INDEX_NAME,
                source_table_name=embeddings_table,
                pipeline_type="TRIGGERED",
                primary_key="item_id",
                embedding_dimension=384,
                embedding_vector_column="item_desc_embedding"
            )
            
            print(f"✅ Vector Search index created: {VECTOR_INDEX_NAME}")
            print()
            print("⏳ Waiting for initial indexing to complete (this may take 10-20 minutes)...")
            print("   You can continue to next cells while indexing happens in background")
            print()
            
            # Wait for index to be ready
            ready = False
            for i in range(120):  # Wait up to 20 minutes
                try:
                    time.sleep(10)  # Wait 10 seconds between checks
                    
                    index_info = vsc.get_index(
                        endpoint_name=VECTOR_SEARCH_ENDPOINT_NAME, 
                        index_name=VECTOR_INDEX_NAME
                    )
                    index_status = index_info.describe().get('status', {})
                    
                    detailed_state = index_status.get('detailed_state', 'UNKNOWN')
                    ready = index_status.get('ready', False)
                    
                    if ready:
                        print(f"✅ Index is READY! ({i+1} checks, ~{(i+1)*10/60:.1f} minutes)")
                        break
                    else:
                        if (i + 1) % 6 == 0:  # Print every minute
                            print(f"   Status: {detailed_state} - still indexing... ({i+1}/120 checks)")
                        
                except Exception as check_error:
                    if (i + 1) % 6 == 0:
                        print(f"   Checking status... ({i+1}/120)")
            
            if not ready:
                print("⚠️  Index creation timeout - but it may still be processing in background")
                print("   Check index status with: vsc.get_index(...).describe()")
                
        except Exception as create_error:
            print(f"❌ Error creating index: {str(create_error)}")
            print()
            print("Troubleshooting:")
            print("1. Verify workspace has Vector Search enabled")
            print("2. Check table exists and has correct schema")
            print("3. Ensure you have CREATE privilege on the catalog")
            print("4. Try creating index via Databricks UI: Catalog > Create > Vector Search Index")
            raise
    else:
        # Some other error
        print(f"❌ Error accessing index: {error_msg}")
        raise

print()
print("=" * 70)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Load Data and Initialize Cross-Encoder

# COMMAND ----------

# Load source items (Makro) with embeddings
df_source = spark.table(TABLES['embeddings']).filter(F.col("entity_name") == "makro")
source_count = df_source.count()
print(f"Source items (Makro): {source_count:,} rows")

# Load competitor items (Lotuss) - for metadata/verification
df_competitor = spark.table(TABLES['embeddings']).filter(F.col("entity_name") == "lotuss")
competitor_count = df_competitor.count()
print(f"Competitor items (Lotuss): {competitor_count:,} rows")
print()

# Initialize cross-encoder for reranking
from sentence_transformers import CrossEncoder

print("Loading cross-encoder reranker...")
ce = CrossEncoder("BAAI/bge-reranker-v2-m3")
print("✅ Cross-encoder loaded: BAAI/bge-reranker-v2-m3")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. Retrieve Candidates Using Vector Search

# COMMAND ----------

from typing import List, Dict
import numpy as np

def retrieve_and_rerank_vectorsearch(
    item_id: str,
    item_name: str,
    item_embedding: List[float],
    search_k: int = 20,
    rerank_k: int = 10,
    verbose: bool = False
) -> List[Dict]:
    """
    Retrieve candidates using Databricks Vector Search and rerank with cross-encoder
    
    Returns list of dicts with: item_id, product_name, retrieval_score, rerank_score
    """
    
    # 1. Vector Search - retrieve top-k candidates
    # Filter for competitor items (entity_name = 'lotuss') at query time
    results = vsc.get_index(
        endpoint_name=VECTOR_SEARCH_ENDPOINT_NAME,
        index_name=VECTOR_INDEX_NAME
    ).similarity_search(
        query_vector=item_embedding,
        columns=["item_id", "item_desc", "entity_name"],
        filters={"entity_name": "lotuss"},  # Only search competitor items
        num_results=search_k
    )
    
    if verbose:
        print(f"Query: {item_name}")
        print(f"Vector Search results: {len(results.get('result', {}).get('data_array', []))} candidates")
    
    # 2. Parse results
    candidates = []
    data_array = results.get('result', {}).get('data_array', [])
    
    for row in data_array:
        candidates.append({
            'competitor_item_id': row[0],  # item_id
            'competitor_product_name': row[1],  # item_desc
            'entity_name': row[2],
            'retrieval_score': row[3]  # similarity score
        })
    
    if not candidates:
        return []
    
    # 3. Rerank with cross-encoder
    pairs = [(item_name, c['competitor_product_name']) for c in candidates]
    rerank_scores = ce.predict(pairs)
    
    for candidate, score in zip(candidates, rerank_scores):
        candidate['rerank_score'] = float(score)
    
    # 4. Sort by rerank score and take top-k
    reranked = sorted(candidates, key=lambda x: x['rerank_score'], reverse=True)[:rerank_k]
    
    if verbose:
        print(f"Top {rerank_k} after reranking:")
        for i, c in enumerate(reranked[:3], 1):
            print(f"  {i}. {c['competitor_product_name'][:60]} | rerank={c['rerank_score']:.3f} | retrieval={c['retrieval_score']:.3f}")
    
    return reranked

print("✅ Retrieval and reranking function ready")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 7. Process All Source Items - Simple Batch Processing

# COMMAND ----------

print(f"Processing {source_count:,} source items...")
print(f"Retrieving {SEARCH_K} candidates → Reranking to top-{RERANK_K}")
print(f"Using simple batch processing with checkpointing")
print()

# Configuration
BATCH_SIZE = 50  # Process 50 items, then save checkpoint
CHECKPOINT_PATH = f"/dbfs/tmp/vector_search_checkpoint_{DATABASE.replace('.', '_')}.json"

import json
import os
from tqdm import tqdm

# Load checkpoint if exists
processed_items = set()
all_candidates = []

if os.path.exists(CHECKPOINT_PATH):
    with open(CHECKPOINT_PATH, 'r') as f:
        checkpoint_data = json.load(f)
        processed_items = set(checkpoint_data.get('processed_items', []))
        all_candidates = checkpoint_data.get('candidates', [])
    print(f"✅ Resumed from checkpoint: {len(processed_items)} items already processed")
    print()

# Collect source items
source_items = df_source.select("item_id", "item_desc", "item_desc_embedding").collect()

print("Starting processing...")
start_time = time.time()

errors = []
batch_candidates = []

for idx, row in enumerate(tqdm(source_items, desc="Processing items"), 1):
    item_id = row['item_id']
    
    # Skip if already processed
    if item_id in processed_items:
        continue
    
    try:
        item_name = row['item_desc']
        item_embedding = row['item_desc_embedding']
        
        # Retrieve and rerank using existing function
        candidates = retrieve_and_rerank_vectorsearch(
            item_id=item_id,
            item_name=item_name,
            item_embedding=item_embedding,
            search_k=SEARCH_K,
            rerank_k=RERANK_K,
            verbose=False
        )
        
        # Add source item info to each candidate
        for candidate in candidates:
            batch_candidates.append({
                'company_name': 'makro',
                'item_id': item_id,
                'product_name': item_name,
                'competitor_name': 'lotuss',
                'competitor_item_id': candidate['competitor_item_id'],
                'competitor_product_name': candidate['competitor_product_name'],
                'retrieval_score': candidate['retrieval_score'],
                'rerank_score': candidate['rerank_score'],
                'considered_for_llm_matching': 0
            })
        
        processed_items.add(item_id)
        
        # Checkpoint every BATCH_SIZE items
        if len(processed_items) % BATCH_SIZE == 0:
            all_candidates.extend(batch_candidates)
            
            # Save checkpoint
            with open(CHECKPOINT_PATH, 'w') as f:
                json.dump({
                    'processed_items': list(processed_items),
                    'candidates': all_candidates
                }, f)
            
            batch_candidates = []
            
            # Progress update
            elapsed = time.time() - start_time
            rate = len(processed_items) / (elapsed / 60)
            remaining = (source_count - len(processed_items)) / rate if rate > 0 else 0
            print(f"\n  Progress: {len(processed_items)}/{source_count} ({len(processed_items)/source_count*100:.1f}%)")
            print(f"  Rate: {rate:.1f} items/min | Est. remaining: {remaining:.1f} min")
            
    except Exception as e:
        error_msg = str(e)
        print(f"\n  ❌ Error processing {item_id}: {error_msg[:100]}")
        errors.append({'item_id': item_id, 'error': error_msg})

# Add remaining batch
all_candidates.extend(batch_candidates)

# Final checkpoint
with open(CHECKPOINT_PATH, 'w') as f:
    json.dump({
        'processed_items': list(processed_items),
        'candidates': all_candidates
    }, f)

elapsed_time = time.time() - start_time

print()
print(f"✅ Processing complete!")
print(f"   Total candidates retrieved: {len(all_candidates):,}")
print(f"   Errors: {len(errors)}")
print(f"   Time taken: {elapsed_time/60:.1f} minutes ({elapsed_time/3600:.2f} hours)")
print(f"   Rate: {len(processed_items)/(elapsed_time/60):.1f} items/minute")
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

print(f"✅ Candidates saved to {OUTPUT_TABLES['candidates']}")
print(f"   Total rows: {df_candidates_final.count():,}")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 9. Statistics and Verification

# COMMAND ----------

# Verify saved data
df_verify = spark.table(OUTPUT_TABLES['candidates'])

print("=" * 70)
print("CANDIDATE RETRIEVAL STATISTICS")
print("=" * 70)

total_source = source_count
total_candidates = df_verify.count()
avg_candidates = total_candidates / total_source if total_source > 0 else 0

print(f"Source items: {total_source:,}")
print(f"Total candidate pairs: {total_candidates:,}")
print(f"Average candidates per source item: {avg_candidates:.1f}")
print()

# Score distributions
print("Rerank score distribution:")
df_verify.select("rerank_score").summary("min", "25%", "50%", "75%", "max").show()

print("Retrieval score distribution:")
df_verify.select("retrieval_score").summary("min", "25%", "50%", "75%", "max").show()

# Sample results
print("Sample candidates:")
sample_item_id = df_verify.select("item_id").first()[0]
print(f"Top candidates for item {sample_item_id}:")
(df_verify
    .filter(F.col("item_id") == sample_item_id)
    .orderBy(F.desc("rerank_score"))
    .select("product_name", "competitor_product_name", "retrieval_score", "rerank_score")
    .show(truncate=False)
)

print("=" * 70)
print("✅ Candidate retrieval complete - Ready for LLM matching")
print("=" * 70)
