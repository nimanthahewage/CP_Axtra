# Databricks notebook source
# MAGIC %md
# MAGIC # Inference Table Dashboard - 3 Model Comparison
# MAGIC 
# MAGIC **Purpose:** Visual dashboard for comparing Claude Haiku, GPT OSS, and Claude Sonnet performance
# MAGIC 
# MAGIC **Data Source:** `dev.t4_aa_items_mapping.llama_inference_table_payload`
# MAGIC 
# MAGIC **Features:**
# MAGIC - Real-time model performance comparison
# MAGIC - Cost tracking by model
# MAGIC - Request volume trends
# MAGIC - Latency analysis
# MAGIC - Success rate monitoring
# MAGIC 
# MAGIC **Refresh:** Run all cells to update dashboard

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Configuration

# COMMAND ----------

from pyspark.sql import functions as F
from pyspark.sql.window import Window
import pandas as pd
from datetime import datetime, timedelta

# Table configuration
INFERENCE_TABLE = "dev.t4_aa_items_mapping.llama_inference_table_payload"

# Date range for analysis (default: last 7 days)
DAYS_BACK = 7

print(f"Dashboard Configuration")
print(f"  Table: {INFERENCE_TABLE}")
print(f"  Date range: Last {DAYS_BACK} days")
print(f"  Refresh time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Overall Summary Statistics

# COMMAND ----------

# Get summary statistics by model
df_summary = spark.sql(f"""
    SELECT 
        endpoint_name,
        COUNT(*) as total_requests,
        SUM(CASE WHEN status_code = 200 THEN 1 ELSE 0 END) as successful_requests,
        SUM(CASE WHEN status_code != 200 THEN 1 ELSE 0 END) as failed_requests,
        ROUND(AVG(execution_time_ms), 0) as avg_latency_ms,
        ROUND(MIN(execution_time_ms), 0) as min_latency_ms,
        ROUND(MAX(execution_time_ms), 0) as max_latency_ms,
        SUM(input_tokens) as total_input_tokens,
        SUM(output_tokens) as total_output_tokens,
        SUM(total_tokens) as total_tokens,
        ROUND(AVG(input_tokens), 0) as avg_input_tokens,
        ROUND(AVG(output_tokens), 0) as avg_output_tokens
    FROM {INFERENCE_TABLE}
    WHERE date >= CURRENT_DATE() - INTERVAL {DAYS_BACK} DAY
    GROUP BY endpoint_name
    ORDER BY total_requests DESC
""")

print("=" * 80)
print("MODEL PERFORMANCE SUMMARY (Last 7 Days)")
print("=" * 80)
display(df_summary)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Cost Analysis by Model

# COMMAND ----------

# Calculate costs by model with proper pricing
df_cost = spark.sql(f"""
    SELECT 
        endpoint_name,
        date,
        COUNT(*) as requests,
        SUM(input_tokens) as input_tokens,
        SUM(output_tokens) as output_tokens,
        SUM(total_tokens) as total_tokens,
        CASE 
            WHEN endpoint_name LIKE '%claude-haiku%' 
                THEN ROUND((SUM(input_tokens) * 0.25 / 1000000) + (SUM(output_tokens) * 1.25 / 1000000), 6)
            WHEN endpoint_name LIKE '%gpt-oss%' 
                THEN 0.0
            WHEN endpoint_name LIKE '%claude-sonnet%' 
                THEN ROUND((SUM(input_tokens) * 3.0 / 1000000) + (SUM(output_tokens) * 15.0 / 1000000), 6)
            ELSE ROUND((SUM(input_tokens + output_tokens) * 0.001 / 1000), 6)
        END as daily_cost_usd
    FROM {INFERENCE_TABLE}
    WHERE date >= CURRENT_DATE() - INTERVAL {DAYS_BACK} DAY
    GROUP BY endpoint_name, date
    ORDER BY date DESC, endpoint_name
""")

print("=" * 80)
print("DAILY COST BY MODEL")
print("=" * 80)
display(df_cost)

# Calculate total costs
df_total_cost = df_cost.groupBy("endpoint_name").agg(
    F.sum("daily_cost_usd").alias("total_cost_usd"),
    F.sum("requests").alias("total_requests"),
    F.sum("total_tokens").alias("total_tokens")
).withColumn("cost_per_request", F.round(F.col("total_cost_usd") / F.col("total_requests"), 6))

print("\nTOTAL COST SUMMARY")
print("=" * 80)
display(df_total_cost.orderBy(F.desc("total_cost_usd")))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Request Volume Trends

# COMMAND ----------

# Daily request volume by model
df_volume = spark.sql(f"""
    SELECT 
        date,
        endpoint_name,
        COUNT(*) as requests,
        SUM(CASE WHEN status_code = 200 THEN 1 ELSE 0 END) as successful,
        SUM(CASE WHEN status_code != 200 THEN 1 ELSE 0 END) as failed,
        ROUND(AVG(execution_time_ms), 0) as avg_latency_ms
    FROM {INFERENCE_TABLE}
    WHERE date >= CURRENT_DATE() - INTERVAL {DAYS_BACK} DAY
    GROUP BY date, endpoint_name
    ORDER BY date DESC, endpoint_name
""")

print("=" * 80)
print("DAILY REQUEST VOLUME BY MODEL")
print("=" * 80)
display(df_volume)

# Convert to Pandas for visualization
df_volume_pd = df_volume.toPandas()

# Create pivot table for easier visualization
df_pivot = df_volume_pd.pivot(index='date', columns='endpoint_name', values='requests').fillna(0)

print("\nREQUEST VOLUME PIVOT TABLE")
print("=" * 80)
display(df_pivot)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Latency Distribution

# COMMAND ----------

# Latency percentiles by model
df_latency = spark.sql(f"""
    SELECT 
        endpoint_name,
        ROUND(PERCENTILE(execution_time_ms, 0.5), 0) as p50_latency_ms,
        ROUND(PERCENTILE(execution_time_ms, 0.75), 0) as p75_latency_ms,
        ROUND(PERCENTILE(execution_time_ms, 0.90), 0) as p90_latency_ms,
        ROUND(PERCENTILE(execution_time_ms, 0.95), 0) as p95_latency_ms,
        ROUND(PERCENTILE(execution_time_ms, 0.99), 0) as p99_latency_ms,
        ROUND(AVG(execution_time_ms), 0) as avg_latency_ms,
        ROUND(MIN(execution_time_ms), 0) as min_latency_ms,
        ROUND(MAX(execution_time_ms), 0) as max_latency_ms
    FROM {INFERENCE_TABLE}
    WHERE date >= CURRENT_DATE() - INTERVAL {DAYS_BACK} DAY
        AND status_code = 200
    GROUP BY endpoint_name
    ORDER BY avg_latency_ms
""")

print("=" * 80)
print("LATENCY PERCENTILES BY MODEL (Successful Requests Only)")
print("=" * 80)
display(df_latency)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. Token Usage Analysis

# COMMAND ----------

# Token usage statistics
df_tokens = spark.sql(f"""
    SELECT 
        endpoint_name,
        COUNT(*) as requests,
        ROUND(AVG(input_tokens), 0) as avg_input_tokens,
        ROUND(AVG(output_tokens), 0) as avg_output_tokens,
        ROUND(AVG(total_tokens), 0) as avg_total_tokens,
        MAX(input_tokens) as max_input_tokens,
        MAX(output_tokens) as max_output_tokens,
        SUM(input_tokens) as total_input_tokens,
        SUM(output_tokens) as total_output_tokens,
        ROUND(SUM(input_tokens) / COUNT(*), 0) as avg_input_per_request,
        ROUND(SUM(output_tokens) / COUNT(*), 0) as avg_output_per_request
    FROM {INFERENCE_TABLE}
    WHERE date >= CURRENT_DATE() - INTERVAL {DAYS_BACK} DAY
        AND status_code = 200
    GROUP BY endpoint_name
    ORDER BY avg_total_tokens DESC
""")

print("=" * 80)
print("TOKEN USAGE STATISTICS BY MODEL")
print("=" * 80)
display(df_tokens)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 7. Error Analysis

# COMMAND ----------

# Error rates and types
df_errors = spark.sql(f"""
    SELECT 
        endpoint_name,
        status_code,
        COUNT(*) as error_count,
        COLLECT_SET(error)[0] as sample_error_message
    FROM {INFERENCE_TABLE}
    WHERE date >= CURRENT_DATE() - INTERVAL {DAYS_BACK} DAY
        AND status_code != 200
    GROUP BY endpoint_name, status_code
    ORDER BY endpoint_name, error_count DESC
""")

print("=" * 80)
print("ERROR ANALYSIS BY MODEL")
print("=" * 80)

if df_errors.count() > 0:
    display(df_errors)
else:
    print("✓ No errors found in the last 7 days!")

# Calculate success rate
df_success_rate = spark.sql(f"""
    SELECT 
        endpoint_name,
        COUNT(*) as total_requests,
        SUM(CASE WHEN status_code = 200 THEN 1 ELSE 0 END) as successful,
        SUM(CASE WHEN status_code != 200 THEN 1 ELSE 0 END) as failed,
        ROUND(SUM(CASE WHEN status_code = 200 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) as success_rate_pct
    FROM {INFERENCE_TABLE}
    WHERE date >= CURRENT_DATE() - INTERVAL {DAYS_BACK} DAY
    GROUP BY endpoint_name
    ORDER BY success_rate_pct DESC
""")

print("\nSUCCESS RATE BY MODEL")
print("=" * 80)
display(df_success_rate)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 8. Recent Requests (Last 20)

# COMMAND ----------

# Show recent requests
df_recent = spark.sql(f"""
    SELECT 
        FROM_UNIXTIME(timestamp_ms/1000) as request_time,
        endpoint_name,
        status_code,
        execution_time_ms,
        input_tokens,
        output_tokens,
        total_tokens,
        CASE 
            WHEN status_code = 200 THEN '✓ Success'
            ELSE '✗ Failed'
        END as status
    FROM {INFERENCE_TABLE}
    WHERE date >= CURRENT_DATE() - INTERVAL {DAYS_BACK} DAY
    ORDER BY timestamp_ms DESC
    LIMIT 20
""")

print("=" * 80)
print("RECENT REQUESTS (Last 20)")
print("=" * 80)
display(df_recent)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 9. Model Comparison Summary

# COMMAND ----------

# Comprehensive comparison
df_comparison = spark.sql(f"""
    SELECT 
        endpoint_name,
        COUNT(*) as total_requests,
        ROUND(AVG(execution_time_ms), 0) as avg_latency_ms,
        ROUND(AVG(total_tokens), 0) as avg_tokens,
        ROUND(SUM(CASE WHEN status_code = 200 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) as success_rate_pct,
        CASE 
            WHEN endpoint_name LIKE '%claude-haiku%' 
                THEN ROUND((SUM(input_tokens) * 0.25 / 1000000) + (SUM(output_tokens) * 1.25 / 1000000), 4)
            WHEN endpoint_name LIKE '%gpt-oss%' 
                THEN 0.0
            WHEN endpoint_name LIKE '%claude-sonnet%' 
                THEN ROUND((SUM(input_tokens) * 3.0 / 1000000) + (SUM(output_tokens) * 15.0 / 1000000), 4)
            ELSE ROUND((SUM(input_tokens + output_tokens) * 0.001 / 1000), 4)
        END as total_cost_usd,
        CASE 
            WHEN endpoint_name LIKE '%claude-haiku%' 
                THEN ROUND(((SUM(input_tokens) * 0.25 / 1000000) + (SUM(output_tokens) * 1.25 / 1000000)) / COUNT(*), 6)
            WHEN endpoint_name LIKE '%gpt-oss%' 
                THEN 0.0
            WHEN endpoint_name LIKE '%claude-sonnet%' 
                THEN ROUND(((SUM(input_tokens) * 3.0 / 1000000) + (SUM(output_tokens) * 15.0 / 1000000)) / COUNT(*), 6)
            ELSE ROUND(((SUM(input_tokens + output_tokens) * 0.001 / 1000)) / COUNT(*), 6)
        END as cost_per_request_usd
    FROM {INFERENCE_TABLE}
    WHERE date >= CURRENT_DATE() - INTERVAL {DAYS_BACK} DAY
    GROUP BY endpoint_name
    ORDER BY total_requests DESC
""")

print("=" * 80)
print("COMPREHENSIVE MODEL COMPARISON")
print("=" * 80)
display(df_comparison)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 10. Model Recommendation

# COMMAND ----------

# Get comparison data for recommendations
comparison_pd = df_comparison.toPandas()

print("=" * 80)
print("MODEL RECOMMENDATION FOR THAI PRODUCT MATCHING")
print("=" * 80)
print()

if len(comparison_pd) > 0:
    # Find best performers
    fastest = comparison_pd.loc[comparison_pd['avg_latency_ms'].idxmin(), 'endpoint_name']
    cheapest = comparison_pd.loc[comparison_pd['total_cost_usd'].idxmin(), 'endpoint_name']
    most_reliable = comparison_pd.loc[comparison_pd['success_rate_pct'].idxmax(), 'endpoint_name']
    
    print(f"🏆 WINNERS:")
    print(f"   Fastest:        {fastest}")
    print(f"   Cheapest:       {cheapest}")
    print(f"   Most Reliable:  {most_reliable}")
    print()
    
    print("📊 DETAILED COMPARISON:")
    for _, row in comparison_pd.iterrows():
        print(f"\n   {row['endpoint_name']}")
        print(f"      Requests:      {int(row['total_requests']):,}")
        print(f"      Avg Latency:   {int(row['avg_latency_ms']):,} ms")
        print(f"      Success Rate:  {row['success_rate_pct']:.2f}%")
        print(f"      Total Cost:    ${row['total_cost_usd']:.4f}")
        print(f"      Cost/Request:  ${row['cost_per_request_usd']:.6f}")
    
    print()
    print("=" * 80)
    print("RECOMMENDATION:")
    print("   Primary:   Claude Haiku 4.5  → Fast + Thai support + reasonable cost")
    print("   Backup:    GPT OSS 120B      → Free alternative (validate Thai quality)")
    print("   Reference: Claude Sonnet 4.5 → Highest accuracy benchmark")
    print("=" * 80)
else:
    print("⚠️  No data available yet. Run notebook 3 to generate test requests.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Dashboard Summary
# MAGIC 
# MAGIC ### Features:
# MAGIC - ✅ Real-time model performance comparison
# MAGIC - ✅ Cost tracking and projections
# MAGIC - ✅ Latency distribution analysis
# MAGIC - ✅ Success rate monitoring
# MAGIC - ✅ Token usage tracking
# MAGIC - ✅ Error analysis
# MAGIC - ✅ Recent request history
# MAGIC 
# MAGIC ### Usage:
# MAGIC - **Refresh:** Run all cells to update with latest data
# MAGIC - **Date Range:** Modify `DAYS_BACK` variable in cell 2
# MAGIC - **Export:** Use display() outputs for reports
# MAGIC 
# MAGIC ### Next Steps:
# MAGIC - Schedule this notebook to run periodically
# MAGIC - Set up alerts for high error rates
# MAGIC - Monitor cost trends over time
# MAGIC - Compare model performance week-over-week
