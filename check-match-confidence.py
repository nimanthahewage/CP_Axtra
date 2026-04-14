# Databricks notebook source
# MAGIC %md
# MAGIC # Check match_confidence Population Across Endpoints

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC   endpoint_name,
# MAGIC   COUNT(*) as total_records,
# MAGIC   COUNT(match_confidence) as records_with_confidence,
# MAGIC   COUNT(*) - COUNT(match_confidence) as records_without_confidence,
# MAGIC   ROUND(COUNT(match_confidence) * 100.0 / COUNT(*), 1) as pct_with_confidence,
# MAGIC   MIN(match_confidence) as min_confidence,
# MAGIC   MAX(match_confidence) as max_confidence,
# MAGIC   ROUND(AVG(match_confidence), 2) as avg_confidence
# MAGIC FROM dev.t4_aa_items_mapping.inference_table_payload
# MAGIC GROUP BY endpoint_name
# MAGIC ORDER BY endpoint_name

# COMMAND ----------

# MAGIC %md
# MAGIC ## Sample Records Without match_confidence

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC   endpoint_name,
# MAGIC   databricks_request_id,
# MAGIC   timestamp_ms,
# MAGIC   match_status,
# MAGIC   match_confidence,
# MAGIC   json_parse_success,
# MAGIC   source_item_name,
# MAGIC   matched_product_id
# MAGIC FROM dev.t4_aa_items_mapping.inference_table_payload
# MAGIC WHERE match_confidence IS NULL
# MAGIC ORDER BY timestamp_ms DESC
# MAGIC LIMIT 20

# COMMAND ----------

# MAGIC %md
# MAGIC ## Sample Records WITH match_confidence

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC   endpoint_name,
# MAGIC   databricks_request_id,
# MAGIC   timestamp_ms,
# MAGIC   match_status,
# MAGIC   match_confidence,
# MAGIC   json_parse_success,
# MAGIC   source_item_name,
# MAGIC   matched_product_id
# MAGIC FROM dev.t4_aa_items_mapping.inference_table_payload
# MAGIC WHERE match_confidence IS NOT NULL
# MAGIC ORDER BY timestamp_ms DESC
# MAGIC LIMIT 20

# COMMAND ----------

# MAGIC %md
# MAGIC ## Check by Match Status

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC   endpoint_name,
# MAGIC   match_status,
# MAGIC   COUNT(*) as total,
# MAGIC   COUNT(match_confidence) as with_confidence,
# MAGIC   ROUND(AVG(match_confidence), 2) as avg_confidence
# MAGIC FROM dev.t4_aa_items_mapping.inference_table_payload
# MAGIC GROUP BY endpoint_name, match_status
# MAGIC ORDER BY endpoint_name, match_status
