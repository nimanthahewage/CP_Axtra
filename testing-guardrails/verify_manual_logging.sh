#!/bin/bash

# Verify Inference Logging Table

TABLE="dev.t4_aa_items_mapping.llama_inference_table_payload"

echo "Checking manual inference logging table..."
echo "=========================================="
echo ""

# Check if table exists
echo "1. Table metadata:"
databricks tables get "$TABLE" -o json 2>&1 | jq -e '{
  table: .full_name,
  columns: .columns | length,
  format: .data_source_format,
  updated: (.updated_at / 1000 | strftime("%Y-%m-%d %H:%M:%S"))
}' 2>/dev/null

if [ $? -eq 0 ]; then
    echo ""
    echo "✓ Table exists!"
    echo ""
    echo "To query data, run this in your Databricks notebook:"
    echo ""
    echo "spark.sql(\"\"\""
    echo "  SELECT COUNT(*) as total_logs"
    echo "  FROM $TABLE"
    echo "\"\"\").show()"
else
    echo ""
    echo "✗ Table not found"
    echo ""
    echo "The table will be created when you:"
    echo "  1. Run Cell 4 in 1-test-single-endpoint.py"
    echo "  2. First prediction will create and populate the table"
fi

echo ""
echo "=========================================="
echo "Note: This script only checks metadata."
echo "To see actual logged data, run Cell 6 in the notebook."
