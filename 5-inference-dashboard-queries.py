# Databricks notebook source
# MAGIC %md
# MAGIC # AI Gateway Monitoring Dashboard - SQL Queries
# MAGIC 
# MAGIC **Purpose:** Ready-to-use SQL queries for creating dashboard visualizations
# MAGIC 
# MAGIC **IMPORTANT:** Each query below is on a SINGLE LINE for easy copy-paste into Databricks dashboards.
# MAGIC 
# MAGIC **Dashboard:** https://adb-7239123691674759.19.azuredatabricks.net/sql/dashboardsv3/01f0fbe179871bf4af69ec6c1448a1f3
# MAGIC 
# MAGIC ## How to Use:
# MAGIC 1. Open your dashboard
# MAGIC 2. Click "Edit" → "+ Add" → "Visualization"
# MAGIC 3. Select SQL Warehouse: "DEV SQL AI FACTORY"
# MAGIC 4. Copy ONE COMPLETE LINE from cells below
# MAGIC 5. Paste and click "Run"

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 1: Total Cost (Counter Widget)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT SUM(estimated_cost_usd) as total_cost_usd FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 2: Total Requests (Counter Widget)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT COUNT(*) as total_requests FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 3: Average Latency (Counter Widget)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT AVG(execution_time_ms) as avg_latency_ms FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 4: 3-Model Comparison (Table Widget)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT endpoint_name, COUNT(*) as requests, ROUND(SUM(estimated_cost_usd), 6) as total_cost, ROUND(AVG(estimated_cost_usd), 8) as avg_cost_per_request, ROUND(AVG(execution_time_ms), 0) as avg_latency_ms, ROUND(AVG(input_tokens), 0) as avg_input_tokens, ROUND(AVG(output_tokens), 0) as avg_output_tokens, ROUND(SUM(CASE WHEN json_parse_success = true THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) as parse_success_rate_pct, ROUND(SUM(CASE WHEN match_status = 'matched' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) as match_rate_pct, ROUND(AVG(CASE WHEN match_confidence IS NOT NULL THEN match_confidence ELSE 0 END), 2) as avg_confidence FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS GROUP BY endpoint_name ORDER BY total_cost DESC

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 5: Cost Trend by Model (Line Chart)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT DATE_FORMAT(FROM_UNIXTIME(timestamp_ms / 1000), 'yyyy-MM-dd HH:00:00') as hour, endpoint_name, SUM(estimated_cost_usd) as hourly_cost FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS GROUP BY hour, endpoint_name ORDER BY hour DESC

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 6: Cost Distribution (Pie Chart)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT endpoint_name, SUM(estimated_cost_usd) as total_cost FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS GROUP BY endpoint_name

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 7: Daily Cost by Model (Stacked Bar)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT date, endpoint_name, SUM(estimated_cost_usd) as daily_cost, COUNT(*) as request_count FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS GROUP BY date, endpoint_name ORDER BY date DESC, daily_cost DESC

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 8: Cost Efficiency (Table)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT date, endpoint_name, COUNT(*) as requests, ROUND(SUM(estimated_cost_usd), 6) as total_cost, ROUND(AVG(estimated_cost_usd), 8) as cost_per_request, SUM(input_tokens) as total_input_tokens, SUM(output_tokens) as total_output_tokens, ROUND(AVG(execution_time_ms), 0) as avg_latency_ms FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS GROUP BY date, endpoint_name ORDER BY date DESC, total_cost DESC

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 9: JSON Parse Success (Stacked Bar)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT endpoint_name, json_parse_success, COUNT(*) as count FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS GROUP BY endpoint_name, json_parse_success

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 10: Match Status Distribution (Stacked Bar)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT endpoint_name, match_status, COUNT(*) as count FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS GROUP BY endpoint_name, match_status

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 11: Confidence Distribution (Histogram)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT endpoint_name, match_confidence, COUNT(*) as count FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS AND match_confidence IS NOT NULL GROUP BY endpoint_name, match_confidence ORDER BY endpoint_name, match_confidence

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 12: Match Quality Trend (Line Chart)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT DATE_FORMAT(FROM_UNIXTIME(timestamp_ms / 1000), 'yyyy-MM-dd HH:00:00') as hour, endpoint_name, ROUND(AVG(CASE WHEN match_confidence IS NOT NULL THEN match_confidence ELSE 0 END), 2) as avg_confidence FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS GROUP BY hour, endpoint_name ORDER BY hour DESC

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 13: Latency Distribution (Histogram)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT endpoint_name, FLOOR(execution_time_ms / 100) * 100 as latency_bucket, COUNT(*) as count FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS AND execution_time_ms IS NOT NULL GROUP BY endpoint_name, latency_bucket ORDER BY endpoint_name, latency_bucket

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 14: Performance Over Time (Line Chart)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT DATE_FORMAT(FROM_UNIXTIME(timestamp_ms / 1000), 'yyyy-MM-dd HH:00:00') as hour, endpoint_name, AVG(execution_time_ms) as avg_latency_ms, COUNT(*) as request_count FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS GROUP BY hour, endpoint_name ORDER BY hour DESC

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 15: Error Rate by Model (Bar Chart)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT endpoint_name, SUM(CASE WHEN status_code != 200 THEN 1 ELSE 0 END) as errors, COUNT(*) as total, ROUND(SUM(CASE WHEN status_code != 200 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) as error_rate_pct FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS GROUP BY endpoint_name

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 16: Parse Failures (Table)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT endpoint_name, source_item_id, source_item_name, response, error FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS AND json_parse_success = false ORDER BY timestamp_ms DESC LIMIT 100

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 17: Error Trend (Line Chart)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT DATE_FORMAT(FROM_UNIXTIME(timestamp_ms / 1000), 'yyyy-MM-dd HH:00:00') as hour, endpoint_name, SUM(CASE WHEN status_code != 200 OR json_parse_success = false THEN 1 ELSE 0 END) as error_count FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS GROUP BY hour, endpoint_name ORDER BY hour DESC

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 18: Recent Errors (Table)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT DATE_FORMAT(FROM_UNIXTIME(timestamp_ms / 1000), 'yyyy-MM-dd HH:mm:ss') as timestamp, endpoint_name, status_code, json_parse_success, source_item_id, source_item_name, error FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS AND (status_code != 200 OR json_parse_success = false) ORDER BY timestamp_ms DESC LIMIT 100

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 19: Token Usage by Model (Stacked Bar)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT date, endpoint_name, SUM(input_tokens) as total_input_tokens, SUM(output_tokens) as total_output_tokens, SUM(total_tokens) as total_all_tokens FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS GROUP BY date, endpoint_name ORDER BY date DESC, total_all_tokens DESC

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 20: Success Rate Trend (Line Chart)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT DATE_FORMAT(FROM_UNIXTIME(timestamp_ms / 1000), 'yyyy-MM-dd HH:00:00') as hour, endpoint_name, ROUND(SUM(CASE WHEN status_code = 200 AND json_parse_success = true THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) as success_rate_pct FROM dev.t4_aa_items_mapping.inference_table_payload WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS GROUP BY hour, endpoint_name ORDER BY hour DESC

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 11: Match Confidence Over Time (Line Chart)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC   date,
# MAGIC   endpoint_name,
# MAGIC   ROUND(AVG(match_confidence), 3) as avg_confidence
# MAGIC FROM dev.t4_aa_items_mapping.inference_table_payload
# MAGIC WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS
# MAGIC   AND match_confidence IS NOT NULL
# MAGIC GROUP BY date, endpoint_name
# MAGIC ORDER BY date

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 12: Problematic Items Table

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC   source_item_id,
# MAGIC   source_item_name,
# MAGIC   COUNT(*) as total_attempts,
# MAGIC   SUM(CASE WHEN json_parse_success = false THEN 1 ELSE 0 END) as parse_failures,
# MAGIC   SUM(CASE WHEN match_status = 'no_match' THEN 1 ELSE 0 END) as no_matches,
# MAGIC   SUM(CASE WHEN match_status = 'error' THEN 1 ELSE 0 END) as errors,
# MAGIC   ROUND(AVG(match_confidence), 3) as avg_confidence,
# MAGIC   ROUND(SUM(estimated_cost_usd), 6) as total_cost_wasted
# MAGIC FROM dev.t4_aa_items_mapping.inference_table_payload
# MAGIC WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS
# MAGIC   AND source_item_id IS NOT NULL
# MAGIC GROUP BY source_item_id, source_item_name
# MAGIC HAVING parse_failures > 0 OR no_matches = total_attempts OR errors > 0
# MAGIC ORDER BY parse_failures DESC, total_cost_wasted DESC
# MAGIC LIMIT 50

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 13: Latency Trend (Line Chart)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC   DATE_FORMAT(FROM_UNIXTIME(timestamp_ms / 1000), 'yyyy-MM-dd HH:00:00') as hour,
# MAGIC   endpoint_name,
# MAGIC   AVG(execution_time_ms) as avg_latency_ms,
# MAGIC   MIN(execution_time_ms) as min_latency_ms,
# MAGIC   MAX(execution_time_ms) as max_latency_ms
# MAGIC FROM dev.t4_aa_items_mapping.inference_table_payload
# MAGIC WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS
# MAGIC GROUP BY hour, endpoint_name
# MAGIC ORDER BY hour DESC

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 14: Request Volume (Line Chart)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC   DATE_FORMAT(FROM_UNIXTIME(timestamp_ms / 1000), 'yyyy-MM-dd HH:00:00') as hour,
# MAGIC   endpoint_name,
# MAGIC   COUNT(*) as request_count
# MAGIC FROM dev.t4_aa_items_mapping.inference_table_payload
# MAGIC WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS
# MAGIC GROUP BY hour, endpoint_name
# MAGIC ORDER BY hour DESC

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 15: Error Distribution (Pie Chart)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC   match_status,
# MAGIC   COUNT(*) as error_count
# MAGIC FROM dev.t4_aa_items_mapping.inference_table_payload
# MAGIC WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS
# MAGIC   AND (status_code != 200 OR json_parse_success = false OR match_status IN ('error', 'parse_error'))
# MAGIC GROUP BY match_status

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 16: Errors by Model (Stacked Bar)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC   endpoint_name,
# MAGIC   match_status,
# MAGIC   COUNT(*) as error_count
# MAGIC FROM dev.t4_aa_items_mapping.inference_table_payload
# MAGIC WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS
# MAGIC   AND (status_code != 200 OR json_parse_success = false OR match_status IN ('error', 'parse_error'))
# MAGIC GROUP BY endpoint_name, match_status

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 17: Error Details Table

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC   endpoint_name,
# MAGIC   match_status,
# MAGIC   guardrail_triggered,
# MAGIC   COUNT(*) as error_count,
# MAGIC   COUNT(DISTINCT source_item_id) as unique_items_affected,
# MAGIC   LEFT(error, 100) as error_preview
# MAGIC FROM dev.t4_aa_items_mapping.inference_table_payload
# MAGIC WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS
# MAGIC   AND (status_code != 200 OR json_parse_success = false OR match_status = 'error')
# MAGIC GROUP BY endpoint_name, match_status, guardrail_triggered, LEFT(error, 100)
# MAGIC ORDER BY error_count DESC
# MAGIC LIMIT 50

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 18: Recent Errors (Last 50)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC   FROM_UNIXTIME(timestamp_ms / 1000) as timestamp,
# MAGIC   endpoint_name,
# MAGIC   source_item_name,
# MAGIC   match_status,
# MAGIC   json_parse_success,
# MAGIC   status_code,
# MAGIC   LEFT(error, 200) as error_message
# MAGIC FROM dev.t4_aa_items_mapping.inference_table_payload
# MAGIC WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS
# MAGIC   AND (status_code != 200 OR json_parse_success = false OR match_status = 'error')
# MAGIC ORDER BY timestamp_ms DESC
# MAGIC LIMIT 50

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 19: Token Usage Trend (Line Chart)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC   DATE_FORMAT(FROM_UNIXTIME(timestamp_ms / 1000), 'yyyy-MM-dd HH:00:00') as hour,
# MAGIC   endpoint_name,
# MAGIC   SUM(input_tokens) as input_tokens,
# MAGIC   SUM(output_tokens) as output_tokens,
# MAGIC   SUM(total_tokens) as total_tokens
# MAGIC FROM dev.t4_aa_items_mapping.inference_table_payload
# MAGIC WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS
# MAGIC GROUP BY hour, endpoint_name
# MAGIC ORDER BY hour DESC

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query 20: Success Rate Summary

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 
# MAGIC   endpoint_name,
# MAGIC   COUNT(*) as total_requests,
# MAGIC   SUM(CASE WHEN status_code = 200 THEN 1 ELSE 0 END) as successful_requests,
# MAGIC   SUM(CASE WHEN json_parse_success = true THEN 1 ELSE 0 END) as successful_parses,
# MAGIC   SUM(CASE WHEN match_status = 'matched' THEN 1 ELSE 0 END) as successful_matches,
# MAGIC   ROUND(SUM(CASE WHEN status_code = 200 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) as api_success_rate,
# MAGIC   ROUND(SUM(CASE WHEN json_parse_success = true THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) as parse_success_rate,
# MAGIC   ROUND(SUM(CASE WHEN match_status = 'matched' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) as match_success_rate
# MAGIC FROM dev.t4_aa_items_mapping.inference_table_payload
# MAGIC WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS
# MAGIC GROUP BY endpoint_name

# COMMAND ----------

# MAGIC %md
# MAGIC ---
# MAGIC 
# MAGIC ## How to Use These Queries in Lakeview Dashboard
# MAGIC 
# MAGIC 1. **Open your dashboard:** https://adb-7239123691674759.19.azuredatabricks.net/sql/dashboardsv3/01f0fbe179871bf4af69ec6c1448a1f3
# MAGIC 2. **Click "Edit"** in the top right
# MAGIC 3. **Add a widget:**
# MAGIC    - Click "+ Add" → "Visualization"
# MAGIC    - Choose your SQL Warehouse: "DEV SQL AI FACTORY"
# MAGIC    - Paste one of the queries above
# MAGIC    - Click "Run"
# MAGIC    - Choose visualization type (Table, Bar, Line, Pie, Counter, etc.)
# MAGIC    - Configure X/Y axes as needed
# MAGIC    - Click "Save"
# MAGIC 4. **Arrange widgets** by dragging them
# MAGIC 5. **Click "Done Editing"** when finished
# MAGIC 
# MAGIC ### Recommended Dashboard Layout:
# MAGIC 
# MAGIC **Row 1 (KPIs):**
# MAGIC - Query 1: Total Cost (Counter)
# MAGIC - Query 2: Total Requests (Counter)
# MAGIC - Query 3: Average Latency (Counter)
# MAGIC 
# MAGIC **Row 2:**
# MAGIC - Query 4: 3-Model Comparison (Table)
# MAGIC 
# MAGIC **Row 3:**
# MAGIC - Query 5: Cost Trend (Line Chart)
# MAGIC 
# MAGIC **Row 4:**
# MAGIC - Query 6: Cost Distribution (Pie Chart)
# MAGIC - Query 7: Daily Cost (Stacked Bar)
# MAGIC 
# MAGIC **Add more rows as needed for other queries...**
