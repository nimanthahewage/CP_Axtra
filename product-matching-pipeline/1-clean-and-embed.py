# Databricks notebook source
# MAGIC %md
# MAGIC # 1. Clean and Embed - Product Matching Pipeline
# MAGIC 
# MAGIC **Purpose:** Clean product descriptions and generate embeddings for both source and competitor items
# MAGIC 
# MAGIC ## What This Notebook Does:
# MAGIC 1. Load raw product data (Makro source items, Lotuss competitor items)
# MAGIC 2. Clean product descriptions (remove noise, normalize text)
# MAGIC 3. Generate multilingual embeddings using `intfloat/multilingual-e5-small`
# MAGIC 4. Store cleaned data and embeddings in Delta tables
# MAGIC 
# MAGIC ## Dependencies:
# MAGIC - `0-setup-and-config` - AI Gateway configuration
# MAGIC - `utils/clean_utils.py` - Text cleaning functions
# MAGIC - `utils/embedding_utils.py` - Embedding generation functions

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Setup

# COMMAND ----------

# Run configuration notebook
%run ./0-setup-and-config

# COMMAND ----------

# Import PySpark functions
from pyspark.sql import functions as F

# COMMAND ----------

# Load utility modules
%run ./utils/clean_utils

# COMMAND ----------

%run ./utils/embedding_utils

# COMMAND ----------

# Verify functions are loaded
print("✅ Setup complete - Ready for data cleaning and embedding")
print(f"  Source table: {TABLES['source_items']}")
print(f"  Competitor table: {TABLES['competitor_items']}")
print(f"  Embeddings table: {TABLES['embeddings']}")
print()
print("Available functions:")
print(f"  - clean_name_udf: {clean_name_udf}")
print(f"  - embed_passage: {embed_passage}")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Load Raw Data

# COMMAND ----------

# Load source items (Makro)
df_source_raw = spark.table(TABLES['source_items'])
# Rename 'item' to 'item_id' for consistency
df_source = df_source_raw.withColumnRenamed("item", "item_id")
print(f"Source items loaded: {df_source.count():,} rows")
print("\nSource table schema:")
df_source.printSchema()
df_source.display()

# COMMAND ----------

# Load competitor items (Lotuss)
df_competitor_raw = spark.table(TABLES['competitor_items'])
# Rename 'item' to 'item_id' for consistency
df_competitor = df_competitor_raw.withColumnRenamed("item", "item_id")
print(f"Competitor items loaded: {df_competitor.count():,} rows")
print("\nCompetitor table schema:")
df_competitor.printSchema()
df_competitor.display()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Clean Product Descriptions

# COMMAND ----------

print("Cleaning source items...")
df_source_cleaned = (df_source
    .withColumn("item_desc_cleaned", clean_name_udf(F.col("item_desc")))
    .filter(F.col("item_desc_cleaned").isNotNull())
    .filter(F.length(F.col("item_desc_cleaned")) > 0)
)
print(f"Source items after cleaning: {df_source_cleaned.count():,} rows")
df_source_cleaned.display()

# COMMAND ----------

print("Cleaning competitor items...")
df_competitor_cleaned = (df_competitor
    .withColumn("item_desc_cleaned", clean_name_udf(F.col("item_desc")))
    .filter(F.col("item_desc_cleaned").isNotNull())
    .filter(F.length(F.col("item_desc_cleaned")) > 0)
)
print(f"Competitor items after cleaning: {df_competitor_cleaned.count():,} rows")
df_competitor_cleaned.display()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Generate Embeddings
# MAGIC 
# MAGIC Using `intfloat/multilingual-e5-small` (384 dimensions)
# MAGIC - Supports Thai language
# MAGIC - Fast inference
# MAGIC - Good for semantic similarity search

# COMMAND ----------

print("Generating embeddings for source items...")
df_source_embedded = df_source_cleaned.withColumn(
    "item_desc_embedding",
    embed_passage(F.col("item_desc_cleaned"))
)
print(f"Source embeddings generated: {df_source_embedded.count():,} rows")
df_source_embedded.select("item_id", "item_desc", "item_desc_cleaned").display()

# COMMAND ----------

print("Generating embeddings for competitor items...")
df_competitor_embedded = df_competitor_cleaned.withColumn(
    "item_desc_embedding",
    embed_passage(F.col("item_desc_cleaned"))
)
print(f"Competitor embeddings generated: {df_competitor_embedded.count():,} rows")
df_competitor_embedded.select("item_id", "item_desc", "item_desc_cleaned").display()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Save to Delta Tables

# COMMAND ----------

# Add entity name column for source items
df_source_final = df_source_embedded.withColumn("entity_name", F.lit("makro"))

# Add entity name column for competitor items
df_competitor_final = df_competitor_embedded.withColumn("entity_name", F.lit("lotuss"))

# Combine both datasets
df_all_embeddings = df_source_final.select(
    "item_id", "item_desc", "item_desc_cleaned", "item_desc_embedding", "entity_name"
).union(
    df_competitor_final.select(
        "item_id", "item_desc", "item_desc_cleaned", "item_desc_embedding", "entity_name"
    )
)

print(f"Total embeddings to save: {df_all_embeddings.count():,} rows")

# COMMAND ----------

# Save to embeddings table (overwrite mode for fresh start)
df_all_embeddings.write.mode("overwrite").saveAsTable(TABLES['embeddings'])

print(f"✅ Embeddings saved to {TABLES['embeddings']}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. Verification

# COMMAND ----------

# Verify saved data
df_verify = spark.table(TABLES['embeddings'])

print("=" * 70)
print("EMBEDDINGS TABLE VERIFICATION")
print("=" * 70)
print(f"Total rows: {df_verify.count():,}")
print()

# Count by entity
print("Count by entity:")
df_verify.groupBy("entity_name").count().orderBy("entity_name").show()

# Show sample rows
print("Sample rows:")
df_verify.select("entity_name", "item_id", "item_desc", "item_desc_cleaned").show(10, truncate=False)

print("=" * 70)
print("✅ Data cleaning and embedding complete")
print("=" * 70)
