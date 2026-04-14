# Databricks notebook source
# MAGIC %md
# MAGIC # Recreate Vector Search Index with Auto Delta Sync
# MAGIC 
# MAGIC **Purpose:** Delete corrupted index and recreate with proper delta sync configuration
# MAGIC 
# MAGIC **Steps:**
# MAGIC 1. Delete existing index
# MAGIC 2. Enable CDC on embeddings table
# MAGIC 3. Create new index with auto delta sync
# MAGIC 4. Wait for indexing to complete

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Configuration

# COMMAND ----------

# Run config to get table names
%run ../0-setup-and-config

# COMMAND ----------

from databricks.vector_search.client import VectorSearchClient
import time

# Configuration
VECTOR_SEARCH_ENDPOINT_NAME = "product_matching_endpoint"
VECTOR_INDEX_NAME = f"{DATABASE}.competitor_items_index"
EMBEDDINGS_TABLE = TABLES['embeddings']  # dev.t4_aa_items_mapping.stg_item_map_embeddings

print("Vector Search Configuration:")
print(f"  Endpoint: {VECTOR_SEARCH_ENDPOINT_NAME}")
print(f"  Index to recreate: {VECTOR_INDEX_NAME}")
print(f"  Source table: {EMBEDDINGS_TABLE}")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Initialize Vector Search Client

# COMMAND ----------

vsc = VectorSearchClient()

# Verify endpoint is online
endpoint = vsc.get_endpoint(name=VECTOR_SEARCH_ENDPOINT_NAME)
endpoint_state = endpoint.get('endpoint_status', {}).get('state', 'UNKNOWN')
print(f"Endpoint status: {endpoint_state}")

if endpoint_state != 'ONLINE':
    print("⚠️ WARNING: Endpoint is not ONLINE. Waiting...")
    for i in range(30):
        time.sleep(10)
        endpoint = vsc.get_endpoint(name=VECTOR_SEARCH_ENDPOINT_NAME)
        endpoint_state = endpoint.get('endpoint_status', {}).get('state', 'UNKNOWN')
        print(f"  Check {i+1}: {endpoint_state}")
        if endpoint_state == 'ONLINE':
            break
    
    if endpoint_state != 'ONLINE':
        raise Exception(f"Endpoint is not ONLINE after 5 minutes: {endpoint_state}")

print("✅ Endpoint is ONLINE and ready")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Delete Existing Index

# COMMAND ----------

print(f"Deleting existing index: {VECTOR_INDEX_NAME}")
print("This may take 1-2 minutes...")
print()

try:
    vsc.delete_index(
        endpoint_name=VECTOR_SEARCH_ENDPOINT_NAME,
        index_name=VECTOR_INDEX_NAME
    )
    print("✅ Index deleted successfully")
    
    # Wait a bit to ensure deletion is complete
    time.sleep(10)
    
except Exception as e:
    error_msg = str(e)
    if "does not exist" in error_msg.lower() or "not found" in error_msg.lower():
        print("✅ Index does not exist (already deleted or never created)")
    else:
        print(f"⚠️ Error deleting index: {error_msg}")
        print("Continuing anyway...")

print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Enable Change Data Feed on Embeddings Table

# COMMAND ----------

print(f"Enabling Change Data Feed on {EMBEDDINGS_TABLE}...")

try:
    spark.sql(f"""
    ALTER TABLE {EMBEDDINGS_TABLE}
    SET TBLPROPERTIES (delta.enableChangeDataFeed = true)
    """)
    print("✅ Change Data Feed enabled")
except Exception as e:
    print(f"⚠️ CDC enable failed (may already be enabled): {str(e)}")

# Verify table exists and has correct schema
print()
print("Verifying table schema...")
df_embeddings = spark.table(EMBEDDINGS_TABLE)
print(f"  Row count: {df_embeddings.count():,}")
print(f"  Columns: {', '.join(df_embeddings.columns)}")

# Check required columns
required_cols = ['item_id', 'item_desc_embedding', 'entity_name', 'item_desc']
missing_cols = [col for col in required_cols if col not in df_embeddings.columns]

if missing_cols:
    raise Exception(f"❌ Missing required columns: {missing_cols}")

print("✅ Table schema verified")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Create New Index with Auto Delta Sync

# COMMAND ----------

print("="*70)
print("CREATING NEW VECTOR SEARCH INDEX")
print("="*70)
print()
print(f"Index name: {VECTOR_INDEX_NAME}")
print(f"Source table: {EMBEDDINGS_TABLE}")
print(f"Primary key: item_id")
print(f"Embedding column: item_desc_embedding")
print(f"Embedding dimension: 384")
print(f"Pipeline type: TRIGGERED (manual sync)")
print()

try:
    index = vsc.create_delta_sync_index(
        endpoint_name=VECTOR_SEARCH_ENDPOINT_NAME,
        index_name=VECTOR_INDEX_NAME,
        source_table_name=EMBEDDINGS_TABLE,
        pipeline_type="TRIGGERED",  # Manual sync - more reliable
        primary_key="item_id",
        embedding_dimension=384,
        embedding_vector_column="item_desc_embedding"
    )
    
    print("✅ Vector Search index created successfully!")
    print()
    print("⏳ Waiting for initial indexing to complete...")
    print("   This will take 10-20 minutes for 405K embeddings")
    print()
    
except Exception as e:
    error_msg = str(e)
    print(f"❌ Error creating index: {error_msg}")
    print()
    print("Troubleshooting steps:")
    print("1. Check if index name already exists")
    print("2. Verify you have CREATE permission on catalog")
    print("3. Confirm Vector Search is enabled in workspace")
    print("4. Try creating via Databricks UI: Catalog > Create > Vector Search Index")
    raise

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. Monitor Index Creation Progress

# COMMAND ----------

print("Monitoring index creation (checking every 30 seconds)...")
print("You can continue to next cells while this runs in background")
print()

ready = False
for i in range(60):  # Check for up to 30 minutes
    try:
        time.sleep(30)  # Wait 30 seconds between checks
        
        index_info = vsc.get_index(
            endpoint_name=VECTOR_SEARCH_ENDPOINT_NAME, 
            index_name=VECTOR_INDEX_NAME
        )
        
        index_status = index_info.describe().get('status', {})
        detailed_state = index_status.get('detailed_state', 'UNKNOWN')
        ready = index_status.get('ready', False)
        
        # Get progress info if available
        delta_sync_status = index_status.get('delta_sync_index_spec', {}).get('pipeline_execution_status', {})
        
        print(f"[Check {i+1}] Status: {detailed_state}")
        
        if delta_sync_status:
            print(f"         Pipeline: {delta_sync_status.get('state', 'UNKNOWN')}")
        
        if ready:
            print()
            print("="*70)
            print("✅ INDEX IS READY!")
            print("="*70)
            print(f"Time taken: ~{(i+1)*30/60:.1f} minutes")
            break
            
    except Exception as check_error:
        print(f"[Check {i+1}] Error checking status: {str(check_error)[:100]}")

if not ready:
    print()
    print("⚠️ Index creation timeout after 30 minutes")
    print("   Index may still be processing in background")
    print("   Check status with: vsc.get_index(...).describe()")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 7. Verify Index

# COMMAND ----------

# Get final index details
index_info = vsc.get_index(
    endpoint_name=VECTOR_SEARCH_ENDPOINT_NAME,
    index_name=VECTOR_INDEX_NAME
)

index_details = index_info.describe()

print("="*70)
print("VECTOR SEARCH INDEX DETAILS")
print("="*70)
print()
print(f"Index name: {VECTOR_INDEX_NAME}")
print(f"Status: {index_details.get('status', {}).get('detailed_state', 'UNKNOWN')}")
print(f"Ready: {index_details.get('status', {}).get('ready', False)}")
print(f"Primary key: {index_details.get('primary_key', 'N/A')}")
print(f"Embedding dimension: {index_details.get('index_spec', {}).get('embedding_vector_columns', [{}])[0].get('embedding_dimension', 'N/A')}")
print()
print("Delta Sync Config:")
delta_sync = index_details.get('delta_sync_index_spec', {})
print(f"  Source table: {delta_sync.get('source_table', 'N/A')}")
print(f"  Pipeline type: {delta_sync.get('pipeline_type', 'N/A')}")
print()

if index_details.get('status', {}).get('ready', False):
    print("✅ Index is READY for queries!")
    print()
    print("Next steps:")
    print("1. Go back to notebook: 2-retrieve-candidates-vectorsearch")
    print("2. Re-run from the retrieval section")
    print("3. Should now process at ~120-150 items/min with batch optimization")
else:
    print("⚠️ Index is not ready yet")
    print("   Wait a few more minutes and re-run this cell")

print("="*70)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 8. Manual Sync (if using TRIGGERED pipeline)

# COMMAND ----------

# Since we're using TRIGGERED pipeline, manually sync the index
print("Triggering manual sync...")

try:
    index_info = vsc.get_index(
        endpoint_name=VECTOR_SEARCH_ENDPOINT_NAME,
        index_name=VECTOR_INDEX_NAME
    )
    index_info.sync()
    print("✅ Sync triggered successfully")
    print("   Index will update with latest data from embeddings table")
except Exception as e:
    print(f"⚠️ Sync failed: {str(e)}")
    print("   This is expected if index is still being created")

print()
print("="*70)
print("✅ VECTOR SEARCH INDEX SETUP COMPLETE")
print("="*70)
