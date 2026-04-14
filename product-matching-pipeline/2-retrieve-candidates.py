# Databricks notebook source
# MAGIC %md
# MAGIC # 2. Retrieve Candidates - Product Matching Pipeline
# MAGIC 
# MAGIC **Purpose:** Use FAISS vector search + cross-encoder reranking to find top candidate matches
# MAGIC 
# MAGIC ## What This Notebook Does:
# MAGIC 1. Build FAISS index from competitor embeddings
# MAGIC 2. For each source item, retrieve top-k candidates using cosine similarity
# MAGIC 3. Rerank candidates using cross-encoder (`BAAI/bge-reranker-v2-m3`)
# MAGIC 4. Save candidate matches to Delta table for LLM matching
# MAGIC 
# MAGIC ## Dependencies:
# MAGIC - `0-setup-and-config` - Configuration
# MAGIC - `1-clean-and-embed` - Must run first to generate embeddings
# MAGIC - `utils/retrieve_rerank.py` - FAISS retrieval and reranking functions

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Setup

# COMMAND ----------

# Run configuration notebook
%run ./0-setup-and-config

# COMMAND ----------

!pip install faiss-cpu sentence-transformers -q

# COMMAND ----------

import numpy as np
import pandas as pd
from pyspark.sql import functions as F

# COMMAND ----------

# Load retrieval utilities
%run ./utils/retrieve_rerank

# COMMAND ----------

print("✅ Setup complete - Ready for candidate retrieval")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Load Embeddings

# COMMAND ----------

# Load source items (Makro) with embeddings
df_source = spark.table(TABLES['embeddings']).filter(F.col("entity_name") == "makro")
print(f"Source items: {df_source.count():,} rows")
df_source.display()

# COMMAND ----------

# Load competitor items (Lotuss) with embeddings
df_competitor = spark.table(TABLES['embeddings']).filter(F.col("entity_name") == "lotuss")
print(f"Competitor items: {df_competitor.count():,} rows")
df_competitor.display()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Create FAISS Index for Competitors

# COMMAND ----------

print("Building FAISS index from competitor embeddings...")
competitor_pdf, competitor_index = create_faiss_index_from_spark_df(
    df_competitor, 
    'item_desc_embedding'
)
print(f"✅ FAISS index created: {len(competitor_pdf):,} items indexed")
print(f"   Embedding dimension: {competitor_index.d}")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Initialize Cross-Encoder Reranker

# COMMAND ----------

from sentence_transformers import CrossEncoder

print("Loading cross-encoder reranker...")
ce = CrossEncoder("BAAI/bge-reranker-v2-m3")
print("✅ Cross-encoder loaded: BAAI/bge-reranker-v2-m3")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Retrieve and Rerank Candidates
# MAGIC 
# MAGIC **Strategy:**
# MAGIC - Retrieve top 20 candidates using FAISS (fast cosine similarity)
# MAGIC - Rerank to top 10 using cross-encoder (more accurate but slower)

# COMMAND ----------

# Parameters
SEARCH_K = 20  # Number of candidates to retrieve from FAISS
RERANK_K = 10  # Number of final candidates after reranking

print(f"Retrieval configuration:")
print(f"  FAISS retrieval: top-{SEARCH_K}")
print(f"  Cross-encoder reranking: top-{RERANK_K}")
print()

# COMMAND ----------

# Retrieve candidates for all source items
df_candidates = get_candidate_table(
    df_source, 
    index=competitor_index, 
    index_pdf=competitor_pdf,
    cross_encoder=ce,
    company_name='makro', 
    competitor_name='lotuss',
    query_is_our_item=True,
    query_id_col='item_id', 
    query_cleaned_text_col='item_desc_cleaned',
    query_text_col='item_desc', 
    query_embedding_col='item_desc_embedding',
    index_id_col='item_id', 
    index_cleaned_text_col='item_desc_cleaned',
    index_text_col='item_desc',
    search_k=SEARCH_K,
    rerank_k=RERANK_K,
    verbose=True
)

print(f"✅ Candidate retrieval complete: {df_candidates.count():,} candidate pairs")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. Review Retrieved Candidates

# COMMAND ----------

# Show sample candidates
print("Sample retrieved candidates:")
df_candidates.display()

# COMMAND ----------

# Statistics
print("=" * 70)
print("RETRIEVAL STATISTICS")
print("=" * 70)

total_source = df_source.count()
total_candidates = df_candidates.count()
avg_candidates = total_candidates / total_source if total_source > 0 else 0

print(f"Source items: {total_source:,}")
print(f"Total candidate pairs: {total_candidates:,}")
print(f"Average candidates per source item: {avg_candidates:.1f}")
print()

# Score distribution
print("Rerank score distribution:")
df_candidates.select("rerank_score").summary("min", "25%", "50%", "75%", "max").show()

print("=" * 70)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 7. Save Candidates to Delta Table

# COMMAND ----------

# Add metadata columns
df_candidates_final = df_candidates.withColumn(
    "retrieval_timestamp", F.current_timestamp()
).withColumn(
    "retrieval_method", F.lit("faiss_cosine_bge_reranker")
).withColumn(
    "search_k", F.lit(SEARCH_K)
).withColumn(
    "rerank_k", F.lit(RERANK_K)
)

# Save to candidates table
df_candidates_final.write.mode("overwrite").saveAsTable(OUTPUT_TABLES['candidates'])

print(f"✅ Candidates saved to {OUTPUT_TABLES['candidates']}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 8. Verification

# COMMAND ----------

# Verify saved candidates
df_verify = spark.table(OUTPUT_TABLES['candidates'])

print("=" * 70)
print("CANDIDATES TABLE VERIFICATION")
print("=" * 70)
print(f"Total rows: {df_verify.count():,}")
print()

# Show top candidates for a sample item
sample_item_id = df_verify.select("item_id").first()[0]
print(f"Top candidates for sample item {sample_item_id}:")
(df_verify
    .filter(F.col("item_id") == sample_item_id)
    .orderBy(F.desc("rerank_score"))
    .select("product_name", "competitor_product_name", "retrieval_score", "rerank_score")
    .show(truncate=False)
)

print("=" * 70)
print("✅ Candidate retrieval complete - Ready for LLM matching")
print("=" * 70)
