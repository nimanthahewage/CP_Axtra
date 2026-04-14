# Databricks notebook source
# MAGIC %md
# MAGIC # Trace Makro Data Flow
# MAGIC 
# MAGIC Track where Makro items get filtered or reduced through the pipeline

# COMMAND ----------

%run ./0-setup-and-config

# COMMAND ----------

from pyspark.sql import functions as F

print("=" * 80)
print("TRACING MAKRO DATA FLOW THROUGH PIPELINE")
print("=" * 80)
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 1: Original Source Data

# COMMAND ----------

print("STEP 1: Original Source Table (dbk_sample_data)")
print("-" * 80)

df_original = spark.table("dev.t4_aa_items_mapping.dbk_sample_data")
total_original = df_original.count()
makro_original = df_original.filter(F.col("entity_name") == "makro").count()

print(f"Total records: {total_original:,}")
print(f"Makro records: {makro_original:,}")
print()

# COMMAND ----------

# Check if there are any null or empty descriptions in Makro items
makro_data = df_original.filter(F.col("entity_name") == "makro")

null_desc = makro_data.filter(F.col("item_desc").isNull()).count()
empty_desc = makro_data.filter(F.length(F.trim(F.col("item_desc"))) == 0).count()

print(f"Makro items with NULL item_desc: {null_desc}")
print(f"Makro items with EMPTY item_desc: {empty_desc}")
print()

if makro_original > 0:
    print("Sample Makro items from source:")
    makro_data.select("item_id", "item", "item_desc", "entity_name").show(20, truncate=False)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 2: After Text Cleaning (Notebook 1 Logic)

# COMMAND ----------

print("STEP 2: Simulating Notebook 1 Cleaning Logic")
print("-" * 80)

# Load clean_name_udf
%run ./utils/clean_utils

# Apply same cleaning as notebook 1
df_after_rename = df_original.withColumnRenamed("item", "item_id")
df_after_cleaning = df_after_rename.withColumn("item_desc_cleaned", clean_name_udf(F.col("item_desc")))

# Apply filters from notebook 1
df_after_filter = (df_after_cleaning
    .filter(F.col("item_desc_cleaned").isNotNull())
    .filter(F.length(F.col("item_desc_cleaned")) > 0)
)

makro_after_cleaning = df_after_filter.filter(F.col("entity_name") == "makro").count()

print(f"Makro records after cleaning filters: {makro_after_cleaning:,}")
print(f"Lost in cleaning: {makro_original - makro_after_cleaning}")
print()

# Show what got filtered out
if makro_after_cleaning < makro_original:
    print("Makro items REMOVED by cleaning filters:")
    
    makro_before = df_after_cleaning.filter(F.col("entity_name") == "makro")
    makro_after = df_after_filter.filter(F.col("entity_name") == "makro")
    
    removed = makro_before.select("item_id", "item_desc", "item_desc_cleaned").subtract(
        makro_after.select("item_id", "item_desc", "item_desc_cleaned")
    )
    
    removed.show(50, truncate=False)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 3: Embeddings Table (After Notebook 1 Execution)

# COMMAND ----------

print("STEP 3: Embeddings Table (stg_item_map_embeddings)")
print("-" * 80)

df_embeddings = spark.table("dev.t4_aa_items_mapping.stg_item_map_embeddings")
total_embeddings = df_embeddings.count()
makro_embeddings = df_embeddings.filter(F.col("entity_name") == "makro").count()

print(f"Total records in embeddings table: {total_embeddings:,}")
print(f"Makro records in embeddings table: {makro_embeddings:,}")
print(f"Lost from original: {makro_original - makro_embeddings}")
print()

if makro_embeddings > 0:
    print("Makro items in embeddings table:")
    df_embeddings.filter(F.col("entity_name") == "makro").select(
        "item_id", "item", "item_desc", "entity_name"
    ).show(50, truncate=False)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 4: Notebook 2 Filtering

# COMMAND ----------

print("STEP 4: Notebook 2 Retrieval Logic")
print("-" * 80)

# This is what notebook 2 does
df_source_nb2 = spark.table(TABLES['embeddings']).filter(F.col("entity_name") == "makro")
makro_nb2 = df_source_nb2.count()

print(f"Makro records loaded in notebook 2: {makro_nb2:,}")
print("Filter applied: entity_name == 'makro'")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 5: Notebook 3 Test Limit

# COMMAND ----------

print("STEP 5: Notebook 3 Test Data Limit")
print("-" * 80)

# Load candidates table if it exists
try:
    df_candidates = spark.table(OUTPUT_TABLES['candidates'])
    
    df_items_with_candidates = (df_candidates
        .groupBy("item_id", "product_name")
        .agg(
            F.count("*").alias("candidate_count"),
            F.collect_list(
                F.struct(
                    F.col("competitor_item_id").alias("id"),
                    F.col("competitor_product_name").alias("name"),
                    F.col("rerank_score").alias("score")
                )
            ).alias("candidates")
        )
    )
    
    total_with_candidates = df_items_with_candidates.count()
    
    print(f"Source items with candidates: {total_with_candidates:,}")
    print("Notebook 3 applies: .limit(10) for testing")
    print(f"Items processed in notebook 3: 10 (limited for testing)")
    print()
    
except Exception as e:
    print("Candidates table not yet created")
    print(f"Error: {str(e)}")
    print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## Summary: Data Flow

# COMMAND ----------

print("=" * 80)
print("MAKRO DATA FLOW SUMMARY")
print("=" * 80)
print()

summary = f"""
Step 1: Original Source (dbk_sample_data)
        Makro items: {makro_original:,}
        
Step 2: After Cleaning (Notebook 1 logic)
        Makro items: {makro_after_cleaning:,}
        Lost: {makro_original - makro_after_cleaning} items
        Reason: Null or empty item_desc_cleaned after cleaning
        
Step 3: Embeddings Table (stg_item_map_embeddings)
        Makro items: {makro_embeddings:,}
        Lost from original: {makro_original - makro_embeddings} items
        Lost from cleaned: {makro_after_cleaning - makro_embeddings} items
        
Step 4: Notebook 2 Retrieval
        Makro items: {makro_nb2:,}
        Filter: entity_name == 'makro' (no data loss)
        
Step 5: Notebook 3 LLM Matching
        Items processed: 10 (TESTING LIMIT)
        Full dataset available: {makro_nb2:,} items
"""

print(summary)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Analysis: Where Data Was Lost

# COMMAND ----------

print("=" * 80)
print("DATA LOSS ANALYSIS")
print("=" * 80)
print()

if makro_original - makro_after_cleaning > 0:
    print(f"LOSS 1: Cleaning Filters")
    print(f"  {makro_original - makro_after_cleaning} Makro items removed")
    print(f"  Reason: NULL or EMPTY item_desc after text cleaning")
    print()

if makro_after_cleaning - makro_embeddings > 0:
    print(f"LOSS 2: Embeddings Generation")
    print(f"  {makro_after_cleaning - makro_embeddings} Makro items removed")
    print(f"  Reason: Check if notebook 1 was run completely or had errors")
    print()

if makro_original == makro_embeddings:
    print("NO DATA LOSS: All original Makro items are in embeddings table")
    print()

if makro_embeddings == 3 and makro_original > 3:
    print("WARNING: Only 3 Makro items in embeddings table")
    print("Possible causes:")
    print("  1. Notebook 1 was run with .limit(3) or sample data")
    print("  2. Embeddings generation failed partway through")
    print("  3. Source data (dbk_sample_data) only contains 3 Makro items")
    print()

# COMMAND ----------

# Check if we should be using a different source table
print("=" * 80)
print("ALTERNATIVE DATA SOURCES")
print("=" * 80)
print()

# Check sample candidates
try:
    df_sample = spark.table("dev.t4_aa_items_mapping.dbk_sample_candidates")
    sample_makro = df_sample.select("item_id").distinct().count()
    print(f"dbk_sample_candidates: {sample_makro:,} unique Makro items")
except:
    print("dbk_sample_candidates: Not accessible")

# Check full pairs
try:
    df_pairs = spark.table("dev.t4_aa_items_mapping.stg_item_map_pairs")
    pairs_makro = df_pairs.select("item_id").distinct().count()
    print(f"stg_item_map_pairs: {pairs_makro:,} unique source items")
except:
    print("stg_item_map_pairs: Not accessible")

print()
print("Recommendation: Check if dbk_sample_data is the correct source table")
print("or if we should load from sample_candidates/pairs tables instead.")
