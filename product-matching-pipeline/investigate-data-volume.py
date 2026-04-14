# Databricks notebook source
# MAGIC %md
# MAGIC # Data Volume Investigation
# MAGIC 
# MAGIC **Purpose:** Understand data volume to assess FAISS vs Databricks Vector Search decision
# MAGIC 
# MAGIC **Client Update:** More candidate pairs added to tables
# MAGIC 
# MAGIC **Tables to investigate:**
# MAGIC 1. `dev.t4_aa_items_mapping.dbk_sample_candidates` - Candidate item pairs
# MAGIC 2. `dev.t4_aa_items_mapping.stg_item_map_pairs` - Item pairs  
# MAGIC 3. `dev.t4_aa_items_mapping.stg_item_map_embeddings` - Item embeddings
# MAGIC 
# MAGIC **Goal:** Determine if we need to switch from FAISS to Databricks Vector Search

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Check Table Existence and Row Counts

# COMMAND ----------

# Define tables
tables_to_check = [
    "dev.t4_aa_items_mapping.dbk_sample_candidates",
    "dev.t4_aa_items_mapping.stg_item_map_pairs",
    "dev.t4_aa_items_mapping.stg_item_map_embeddings"
]

print("=" * 80)
print("TABLE VOLUME ANALYSIS")
print("=" * 80)
print()

table_stats = {}

for table in tables_to_check:
    try:
        df = spark.table(table)
        row_count = df.count()
        columns = df.columns
        
        table_stats[table] = {
            "row_count": row_count,
            "columns": columns
        }
        
        print(f"✅ {table}")
        print(f"   Rows: {row_count:,}")
        print(f"   Columns: {len(columns)}")
        print()
        
    except Exception as e:
        print(f"❌ {table}")
        print(f"   Error: {str(e)}")
        print()

print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Detailed Analysis - Embeddings Table (Most Important)

# COMMAND ----------

# This is the key table for vector search decision
df_embeddings = spark.table("dev.t4_aa_items_mapping.stg_item_map_embeddings")

print("=" * 80)
print("EMBEDDINGS TABLE ANALYSIS")
print("=" * 80)
print()

# Total count
total_embeddings = df_embeddings.count()
print(f"Total embeddings: {total_embeddings:,}")
print()

# Schema
print("Schema:")
df_embeddings.printSchema()
print()

# Count by entity (if entity_name column exists)
if "entity_name" in df_embeddings.columns:
    print("Count by entity:")
    df_embeddings.groupBy("entity_name").count().orderBy("entity_name").show()
    print()

# Sample data
print("Sample rows:")
df_embeddings.select([c for c in df_embeddings.columns if c != "item_desc_embedding"]).show(5, truncate=False)

# Embedding dimension (check first row)
first_row = df_embeddings.select("item_desc_embedding").first()
if first_row and first_row[0]:
    embedding_dim = len(first_row[0])
    print(f"Embedding dimension: {embedding_dim}")
    print()

print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Detailed Analysis - Candidate Pairs Table

# COMMAND ----------

df_candidates = spark.table("dev.t4_aa_items_mapping.dbk_sample_candidates")

print("=" * 80)
print("CANDIDATE PAIRS TABLE ANALYSIS")
print("=" * 80)
print()

total_candidates = df_candidates.count()
print(f"Total candidate pairs: {total_candidates:,}")
print()

# Schema
print("Schema:")
df_candidates.printSchema()
print()

# Count unique source items
if "item_id" in df_candidates.columns:
    unique_source_items = df_candidates.select("item_id").distinct().count()
    print(f"Unique source items: {unique_source_items:,}")
    avg_candidates = total_candidates / unique_source_items if unique_source_items > 0 else 0
    print(f"Average candidates per source item: {avg_candidates:.1f}")
    print()

# Sample data
print("Sample rows:")
df_candidates.show(5, truncate=False)

print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Detailed Analysis - Item Pairs Table

# COMMAND ----------

df_pairs = spark.table("dev.t4_aa_items_mapping.stg_item_map_pairs")

print("=" * 80)
print("ITEM PAIRS TABLE ANALYSIS")
print("=" * 80)
print()

total_pairs = df_pairs.count()
print(f"Total item pairs: {total_pairs:,}")
print()

# Schema
print("Schema:")
df_pairs.printSchema()
print()

# Sample data
print("Sample rows:")
df_pairs.show(5, truncate=False)

print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Vector Search Decision Analysis

# COMMAND ----------

print("=" * 80)
print("VECTOR SEARCH DECISION MATRIX")
print("=" * 80)
print()

# Get counts
embeddings_count = table_stats.get("dev.t4_aa_items_mapping.stg_item_map_embeddings", {}).get("row_count", 0)
candidates_count = table_stats.get("dev.t4_aa_items_mapping.dbk_sample_candidates", {}).get("row_count", 0)
pairs_count = table_stats.get("dev.t4_aa_items_mapping.stg_item_map_pairs", {}).get("row_count", 0)

print("📊 DATA VOLUME:")
print(f"   Total embeddings (vectors): {embeddings_count:,}")
print(f"   Total candidate pairs: {candidates_count:,}")
print(f"   Total item pairs: {pairs_count:,}")
print()

# Memory estimation for FAISS
# Assuming 384-dim float32 embeddings: 384 * 4 bytes = 1,536 bytes per vector
bytes_per_vector = 384 * 4
memory_mb = (embeddings_count * bytes_per_vector) / (1024 * 1024)
memory_gb = memory_mb / 1024

print("💾 FAISS MEMORY REQUIREMENTS:")
print(f"   Estimated index size: {memory_mb:.1f} MB ({memory_gb:.2f} GB)")
print(f"   Driver node requirement: {memory_gb * 2:.1f} GB RAM minimum (2x for safety)")
print()

# Decision thresholds
print("🎯 DECISION FRAMEWORK:")
print()

if embeddings_count < 100000:
    recommendation = "✅ FAISS (Recommended)"
    reason = "Small dataset, fits easily in memory, zero extra cost"
elif embeddings_count < 500000:
    recommendation = "✅ FAISS (Still Good)"
    reason = "Medium dataset, manageable in memory, cost-effective"
elif embeddings_count < 1000000:
    recommendation = "⚠️  Consider Vector Search"
    reason = "Large dataset, FAISS still works but Vector Search offers better scalability"
else:
    recommendation = "🔴 Vector Search (Recommended)"
    reason = "Very large dataset, FAISS memory constraints, need distributed solution"

print(f"Dataset size: {embeddings_count:,} vectors")
print(f"Recommendation: {recommendation}")
print(f"Reason: {reason}")
print()

# Detailed breakdown
print("📋 DETAILED ASSESSMENT:")
print()
print(f"FAISS Suitability:")
if embeddings_count < 500000:
    print("  ✅ Memory: Fits comfortably in driver node")
    print("  ✅ Performance: Fast search (<100ms)")
    print("  ✅ Cost: $0 additional")
    print("  ✅ Simplicity: Already implemented")
else:
    print("  ⚠️  Memory: Might strain driver node")
    print("  ⚠️  Performance: Slower as index grows")
    print("  ✅ Cost: Still $0 additional")
    print("  ⚠️  Scalability: Limited to single machine")

print()

print(f"Databricks Vector Search Suitability:")
if embeddings_count > 500000:
    print("  ✅ Scalability: Distributed, handles growth")
    print("  ✅ Performance: Consistent fast search")
    print("  ✅ Management: Auto-updates, no rebuilds")
    print("  ⚠️  Cost: ~$75-150/month additional")
else:
    print("  ⚠️  Overkill: Too much for current scale")
    print("  ⚠️  Cost: Unnecessary expense for small dataset")
    print("  ⚠️  Complexity: Extra setup not justified")

print()
print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. Projected Growth Analysis

# COMMAND ----------

print("=" * 80)
print("GROWTH PROJECTION")
print("=" * 80)
print()

print(f"Current embeddings: {embeddings_count:,}")
print()

# Projection scenarios
scenarios = [
    {"name": "Conservative (10% growth/year)", "multiplier": 1.1},
    {"name": "Moderate (25% growth/year)", "multiplier": 1.25},
    {"name": "Aggressive (50% growth/year)", "multiplier": 1.5},
    {"name": "High growth (100% growth/year)", "multiplier": 2.0}
]

print("Projected volume in 1 year:")
print()

for scenario in scenarios:
    projected = int(embeddings_count * scenario["multiplier"])
    memory_projected = (projected * bytes_per_vector) / (1024 * 1024 * 1024)
    
    if projected < 500000:
        status = "✅ FAISS still good"
    elif projected < 1000000:
        status = "⚠️  Consider migration"
    else:
        status = "🔴 Vector Search needed"
    
    print(f"{scenario['name']}:")
    print(f"  Volume: {projected:,} vectors")
    print(f"  Memory: {memory_projected:.2f} GB")
    print(f"  Status: {status}")
    print()

print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 7. Cost-Benefit Analysis

# COMMAND ----------

print("=" * 80)
print("COST-BENEFIT ANALYSIS")
print("=" * 80)
print()

# FAISS costs
print("💰 FAISS COSTS:")
print("  Setup cost: $0 (already implemented)")
print("  Monthly operational cost: $0 (uses existing compute)")
print("  Rebuild cost: ~5-10 min compute per rebuild (negligible)")
print("  Total: $0/month")
print()

# Vector Search costs (estimated)
vectors_in_millions = embeddings_count / 1000000
storage_gb = memory_gb  # Approximate storage
compute_dbus_per_day = 5  # Conservative estimate

print("💰 DATABRICKS VECTOR SEARCH COSTS (Estimated):")
print(f"  Index storage: {storage_gb:.2f} GB × $0.023/GB/month = ${storage_gb * 0.023:.2f}/month")
print(f"  Vector Search compute: {compute_dbus_per_day} DBUs/day × $0.50/DBU × 30 days = ${compute_dbus_per_day * 0.50 * 30:.2f}/month")
print(f"  Setup cost: 2-4 hours engineering time")
print(f"  Total: ~${storage_gb * 0.023 + compute_dbus_per_day * 0.50 * 30:.2f}/month")
print()

# Break-even analysis
vector_search_monthly = storage_gb * 0.023 + compute_dbus_per_day * 0.50 * 30
annual_cost = vector_search_monthly * 12

print("📊 BREAK-EVEN ANALYSIS:")
print(f"  Vector Search annual cost: ${annual_cost:.2f}/year")
print(f"  Break-even if: Time saved > ${annual_cost:.2f} engineering cost/year")
print()

# Time savings estimation
if embeddings_count < 500000:
    time_saved_hours_year = 2  # Minimal savings
    hourly_rate = 100
    value_of_time_saved = time_saved_hours_year * hourly_rate
    worth_it = value_of_time_saved > annual_cost
    
    print(f"  Estimated time saved: {time_saved_hours_year} hours/year")
    print(f"  Value of time saved: ${value_of_time_saved:.2f}/year")
    print(f"  Worth switching: {'✅ YES' if worth_it else '❌ NO'} (${value_of_time_saved:.2f} vs ${annual_cost:.2f})")
else:
    time_saved_hours_year = 20  # Significant savings
    hourly_rate = 100
    value_of_time_saved = time_saved_hours_year * hourly_rate
    worth_it = value_of_time_saved > annual_cost
    
    print(f"  Estimated time saved: {time_saved_hours_year} hours/year")
    print(f"  Value of time saved: ${value_of_time_saved:.2f}/year")
    print(f"  Worth switching: {'✅ YES' if worth_it else '❌ NO'} (${value_of_time_saved:.2f} vs ${annual_cost:.2f})")

print()
print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 8. Final Recommendation

# COMMAND ----------

print("=" * 80)
print("FINAL RECOMMENDATION")
print("=" * 80)
print()

print("📊 DATA SUMMARY:")
print(f"   Total vectors: {embeddings_count:,}")
print(f"   Memory requirement: {memory_gb:.2f} GB")
print(f"   Candidate pairs: {candidates_count:,}")
print()

if embeddings_count < 100000:
    print("🎯 RECOMMENDATION: **KEEP FAISS**")
    print()
    print("✅ Reasons:")
    print("   • Small dataset (<100K vectors)")
    print("   • Fits easily in driver memory")
    print("   • Zero additional cost")
    print("   • Already working perfectly")
    print("   • No performance concerns")
    print()
    print("⏭️  Next steps:")
    print("   • Continue with current FAISS implementation")
    print("   • Monitor growth quarterly")
    print("   • Revisit decision if approaching 500K vectors")
    
elif embeddings_count < 500000:
    print("🎯 RECOMMENDATION: **KEEP FAISS (for now)**")
    print()
    print("✅ Reasons:")
    print("   • Medium dataset (100K-500K vectors)")
    print("   • Still manageable with FAISS")
    print("   • Cost savings significant ($0 vs ~$100/month)")
    print("   • No urgent scalability issues")
    print()
    print("⚠️  Watch for:")
    print("   • Growing rebuild times (>5 minutes)")
    print("   • Memory issues on driver node")
    print("   • Need for real-time updates")
    print()
    print("⏭️  Next steps:")
    print("   • Continue with FAISS for Workstream 2")
    print("   • Plan Vector Search pilot for Workstream 3")
    print("   • Monitor growth monthly")
    
elif embeddings_count < 1000000:
    print("🎯 RECOMMENDATION: **START PLANNING MIGRATION**")
    print()
    print("⚠️  Reasons:")
    print("   • Large dataset (500K-1M vectors)")
    print("   • FAISS approaching memory limits")
    print("   • Rebuild times getting long")
    print("   • Scalability concerns emerging")
    print()
    print("✅ Vector Search benefits:")
    print("   • Distributed indexing")
    print("   • Auto-updates")
    print("   • Better performance at scale")
    print()
    print("⏭️  Next steps:")
    print("   • Complete Workstream 2 with FAISS")
    print("   • Plan Vector Search migration for Q2")
    print("   • Run side-by-side comparison")
    print("   • Budget for ~$100-150/month")
    
else:
    print("🎯 RECOMMENDATION: **MIGRATE TO VECTOR SEARCH**")
    print()
    print("🔴 Reasons:")
    print("   • Very large dataset (>1M vectors)")
    print("   • FAISS memory constraints severe")
    print("   • Performance degradation likely")
    print("   • Scalability critical")
    print()
    print("⏭️  Next steps:")
    print("   • Prioritize Vector Search migration")
    print("   • Allocate 1-2 weeks for migration")
    print("   • Budget approved for managed service")
    print("   • Plan cutover strategy")

print()
print("=" * 80)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Summary Export

# COMMAND ----------

# Create summary dict for easy reference
summary = {
    "total_embeddings": embeddings_count,
    "total_candidates": candidates_count,
    "total_pairs": pairs_count,
    "memory_gb": round(memory_gb, 2),
    "recommendation": recommendation,
    "estimated_cost_faiss_monthly": 0,
    "estimated_cost_vector_search_monthly": round(vector_search_monthly, 2) if embeddings_count > 0 else 0
}

print("📋 SUMMARY FOR REPORTING:")
print(json.dumps(summary, indent=2))

# Store as DataFrame for later reference
summary_df = spark.createDataFrame([summary])
display(summary_df)
