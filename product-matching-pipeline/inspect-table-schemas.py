# Databricks notebook source
# MAGIC %md
# MAGIC # Inspect Table Schemas
# MAGIC 
# MAGIC Quick schema inspection to understand the actual column names

# COMMAND ----------

# Source table (Makro)
print("=" * 80)
print("SOURCE TABLE: dev.t4_aa_items_mapping.item_master_makro")
print("=" * 80)
df_makro = spark.table("dev.t4_aa_items_mapping.item_master_makro")
df_makro.printSchema()
print(f"\nRow count: {df_makro.count():,}")
print("\nSample data:")
df_makro.show(5, truncate=False)

# COMMAND ----------

# Competitor table (Lotuss)
print("=" * 80)
print("COMPETITOR TABLE: dev.t4_aa_items_mapping.item_master_lotuss")
print("=" * 80)
df_lotuss = spark.table("dev.t4_aa_items_mapping.item_master_lotuss")
df_lotuss.printSchema()
print(f"\nRow count: {df_lotuss.count():,}")
print("\nSample data:")
df_lotuss.show(5, truncate=False)

# COMMAND ----------

# Embeddings table
print("=" * 80)
print("EMBEDDINGS TABLE: dev.t4_aa_items_mapping.stg_item_map_embeddings")
print("=" * 80)
df_embeddings = spark.table("dev.t4_aa_items_mapping.stg_item_map_embeddings")
df_embeddings.printSchema()
print(f"\nRow count: {df_embeddings.count():,}")
print("\nSample data:")
df_embeddings.select([c for c in df_embeddings.columns if c != "item_desc_embedding"]).show(5, truncate=False)

# COMMAND ----------

# Item pairs table
print("=" * 80)
print("ITEM PAIRS TABLE: dev.t4_aa_items_mapping.stg_item_map_pairs")
print("=" * 80)
df_pairs = spark.table("dev.t4_aa_items_mapping.stg_item_map_pairs")
df_pairs.printSchema()
print(f"\nRow count: {df_pairs.count():,}")
print("\nSample data:")
df_pairs.show(5, truncate=False)

# COMMAND ----------

# Candidate pairs table
print("=" * 80)
print("CANDIDATE PAIRS TABLE: dev.t4_aa_items_mapping.dbk_sample_candidates")
print("=" * 80)
df_candidates = spark.table("dev.t4_aa_items_mapping.dbk_sample_candidates")
df_candidates.printSchema()
print(f"\nRow count: {df_candidates.count():,}")
print("\nSample data:")
df_candidates.show(5, truncate=False)
