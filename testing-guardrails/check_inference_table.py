#!/usr/bin/env python3
"""
Check if inference table exists and has data
"""
from databricks import sql
import os
from datetime import datetime

# This will use the Databricks CLI profile
connection = sql.connect(
    server_hostname=os.environ.get("DATABRICKS_HOST", "adb-7239123691674759.19.azuredatabricks.net"),
    http_path="/sql/1.0/warehouses/your-warehouse-id",  # Update with actual warehouse
    access_token=os.environ.get("DATABRICKS_TOKEN")
)

cursor = connection.cursor()

# Check if table exists
try:
    cursor.execute("""
        DESCRIBE TABLE dev.t4_aa_items_mapping.llama_inference_table_payload
    """)
    
    print("✓ Table exists: dev.t4_aa_items_mapping.llama_inference_table_payload")
    print("\nTable schema:")
    for row in cursor.fetchall():
        print(f"  {row[0]:30s} {row[1]}")
    
    # Check for recent data
    cursor.execute("""
        SELECT COUNT(*) as count
        FROM dev.t4_aa_items_mapping.llama_inference_table_payload
        WHERE date = CURRENT_DATE()
    """)
    
    count = cursor.fetchone()[0]
    print(f"\n✓ Records today: {count}")
    
    if count > 0:
        # Show latest record
        cursor.execute("""
            SELECT 
                request_id,
                timestamp,
                status_code,
                execution_duration_ms
            FROM dev.t4_aa_items_mapping.llama_inference_table_payload
            WHERE date = CURRENT_DATE()
            ORDER BY timestamp DESC
            LIMIT 1
        """)
        
        print("\nLatest request:")
        row = cursor.fetchone()
        print(f"  Request ID: {row[0]}")
        print(f"  Timestamp:  {row[1]}")
        print(f"  Status:     {row[2]}")
        print(f"  Duration:   {row[3]}ms")
    else:
        print("\n⚠ No records yet - make a request to the endpoint first")
        
except Exception as e:
    print(f"✗ Error: {e}")
    if "Table or view not found" in str(e):
        print("\n⚠ Inference table doesn't exist yet")
        print("  It will be created automatically after the first request to the endpoint")
    
finally:
    cursor.close()
    connection.close()
