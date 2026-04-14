# Databricks notebook source
# MAGIC %md
# MAGIC # Data Source Investigation
# MAGIC 
# MAGIC Investigating why only 3 Makro items in embeddings table

# COMMAND ----------

%run ./0-setup-and-config

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Source Table: dbk_sample_data (Makro items)

# COMMAND ----------

df_source = spark.table("dev.t4_aa_items_mapping.dbk_sample_data")

print("=" * 80)
print("SOURCE TABLE: dev.t4_aa_items_mapping.dbk_sample_data")
print("=" * 80)
print()

# Total count
total_count = df_source.count()
print(f"Total records: {total_count:,}")
print()

# Count by entity
print("Records by entity_name:")
df_source.groupBy("entity_name").count().orderBy("entity_name").display()

# COMMAND ----------

# Schema
print("Schema:")
df_source.printSchema()
print()

# Sample data
print("Sample records:")
df_source.limit(10).display()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Competitor Table: item_master_lotuss

# COMMAND ----------

df_competitor = spark.table("dev.t4_aa_items_mapping.item_master_lotuss")

print("=" * 80)
print("COMPETITOR TABLE: dev.t4_aa_items_mapping.item_master_lotuss")
print("=" * 80)
print()

# Total count
total_count = df_competitor.count()
print(f"Total records: {total_count:,}")
print()

# Count by entity
print("Records by entity_name:")
df_competitor.groupBy("entity_name").count().orderBy("entity_name").display()

# COMMAND ----------

# Schema
print("Schema:")
df_competitor.printSchema()
print()

# Sample data
print("Sample records:")
df_competitor.limit(10).display()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Embeddings Table: stg_item_map_embeddings

# COMMAND ----------

df_embeddings = spark.table("dev.t4_aa_items_mapping.stg_item_map_embeddings")

print("=" * 80)
print("EMBEDDINGS TABLE: dev.t4_aa_items_mapping.stg_item_map_embeddings")
print("=" * 80)
print()

# Total count
total_count = df_embeddings.count()
print(f"Total records: {total_count:,}")
print()

# Count by entity
print("Records by entity_name:")
df_embeddings.groupBy("entity_name").count().orderBy("entity_name").display()

# COMMAND ----------

# Schema
print("Schema:")
df_embeddings.printSchema()
print()

# Sample data
print("Sample records:")
df_embeddings.limit(10).display()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Detailed Comparison

# COMMAND ----------

from pyspark.sql import functions as F

print("=" * 80)
print("COMPARISON: Source vs Embeddings")
print("=" * 80)
print()

# Get counts from both tables
source_counts = df_source.groupBy("entity_name").count().withColumnRenamed("count", "source_count")
embeddings_counts = df_embeddings.groupBy("entity_name").count().withColumnRenamed("count", "embeddings_count")

# Join to compare
comparison = source_counts.join(embeddings_counts, on="entity_name", how="full_outer").fillna(0)
comparison.display()

# COMMAND ----------

# Check if there's a filter applied when creating embeddings
print("Checking for potential filters:")
print()

# Check for missing items
missing_items = df_source.join(
    df_embeddings.select("item_id").distinct(),
    on="item_id",
    how="left_anti"
)

missing_count = missing_items.count()
print(f"Items in source but NOT in embeddings: {missing_count:,}")

if missing_count > 0:
    print()
    print("Sample missing items:")
    missing_items.limit(20).display()

# COMMAND ----------

# Check specific Makro items
print("=" * 80)
print("MAKRO ITEMS ANALYSIS")
print("=" * 80)
print()

makro_source = df_source.filter(F.col("entity_name") == "makro")
makro_embeddings = df_embeddings.filter(F.col("entity_name") == "makro")

print(f"Makro items in source table: {makro_source.count():,}")
print(f"Makro items in embeddings table: {makro_embeddings.count():,}")
print()

print("Makro items in source:")
makro_source.select("item_id", "item", "item_desc", "entity_name").display()

print()
print("Makro items in embeddings:")
makro_embeddings.select("item_id", "item", "item_desc", "entity_name").display()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Item Pairs Table: dbk_sample_candidates

# COMMAND ----------

df_sample_candidates = spark.table("dev.t4_aa_items_mapping.dbk_sample_candidates")

print("=" * 80)
print("ITEM PAIRS TABLE: dev.t4_aa_items_mapping.dbk_sample_candidates")
print("=" * 80)
print()

# Total count
total_count = df_sample_candidates.count()
print(f"Total pairs: {total_count:,}")
print()

# Schema
print("Schema:")
df_sample_candidates.printSchema()
print()

# Sample data
print("Sample pairs:")
df_sample_candidates.limit(10).display()

# COMMAND ----------

# Count unique source items
unique_source = df_sample_candidates.select("item_id").distinct().count()
unique_competitor = df_sample_candidates.select("competitor_item_id").distinct().count()

print(f"Unique source items (Makro): {unique_source:,}")
print(f"Unique competitor items (Lotuss): {unique_competitor:,}")
print()

# Check entity distribution
print("Pairs by entity:")
df_sample_candidates.groupBy("entity_name").count().orderBy("entity_name").display()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. Full Item Pairs Table: stg_item_map_pairs

# COMMAND ----------

df_full_pairs = spark.table("dev.t4_aa_items_mapping.stg_item_map_pairs")

print("=" * 80)
print("FULL ITEM PAIRS TABLE: dev.t4_aa_items_mapping.stg_item_map_pairs")
print("=" * 80)
print()

# Total count
total_count = df_full_pairs.count()
print(f"Total pairs: {total_count:,}")
print()

# Schema
print("Schema:")
df_full_pairs.printSchema()
print()

# Sample data
print("Sample pairs:")
df_full_pairs.limit(10).display()

# COMMAND ----------

# Count unique items in pairs
unique_source = df_full_pairs.select("item_id").distinct().count()
unique_competitor = df_full_pairs.select("competitor_item_id").distinct().count()

print(f"Unique source items: {unique_source:,}")
print(f"Unique competitor items: {unique_competitor:,}")
print()

# Check entity distribution
print("Pairs by entity:")
df_full_pairs.groupBy("entity_name").count().orderBy("entity_name").display()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 7. Data Source Summary

# COMMAND ----------

print("=" * 80)
print("DATA SOURCE SUMMARY")
print("=" * 80)
print()

summary_data = [
    ("dbk_sample_data", "Source items (Makro)", df_source.count(), 
     df_source.filter(F.col("entity_name") == "makro").count()),
    ("item_master_lotuss", "Competitor items (Lotuss)", df_competitor.count(),
     df_competitor.filter(F.col("entity_name") == "lotuss").count()),
    ("stg_item_map_embeddings", "Item embeddings", df_embeddings.count(),
     df_embeddings.filter(F.col("entity_name") == "makro").count()),
    ("dbk_sample_candidates", "Sample pairs", df_sample_candidates.count(),
     df_sample_candidates.select("item_id").distinct().count()),
    ("stg_item_map_pairs", "Full pairs", df_full_pairs.count(),
     df_full_pairs.select("item_id").distinct().count())
]

from pyspark.sql import Row
summary_df = spark.createDataFrame([
    Row(table=row[0], description=row[1], total_records=row[2], makro_or_unique=row[3])
    for row in summary_data
])

summary_df.display()

# COMMAND ----------

# Check relationship between tables
print("=" * 80)
print("TABLE RELATIONSHIPS")
print("=" * 80)
print()

# Check if sample_candidates items are in embeddings
sample_items_in_embeddings = df_sample_candidates.select("item_id").distinct().join(
    df_embeddings.select("item_id").distinct(),
    on="item_id",
    how="inner"
).count()

print(f"Sample candidates items found in embeddings: {sample_items_in_embeddings:,} / {unique_source:,}")

# Check if full pairs items are in embeddings  
full_pairs_items_in_embeddings = df_full_pairs.select("item_id").distinct().join(
    df_embeddings.select("item_id").distinct(),
    on="item_id",
    how="inner"
).count()

full_pairs_unique = df_full_pairs.select("item_id").distinct().count()
print(f"Full pairs items found in embeddings: {full_pairs_items_in_embeddings:,} / {full_pairs_unique:,}")
