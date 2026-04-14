# AI Gateway Monitoring Dashboard Guide

**Dashboard Location:** `/Workspace/Users/nimantha.hewage@lotuss.com/AI Gateway Monitoring Dashboard NEW.lvdash.json`

## Overview

Comprehensive 5-page dashboard tracking all aspects of your 3-model Thai product matching system using the enhanced 24-field inference table schema.

---

## 📊 Page 1: Executive Summary

**Purpose:** High-level overview for stakeholders

### Key Metrics (KPIs):
- **💰 Total Cost (7 days):** Real-time spend across all models
- **📈 Total Requests:** Volume of API calls made
- **⚡ Avg Latency:** Average response time in milliseconds

### Visualizations:
1. **3-Model Comparison Table**
   - Shows: Requests, Total Cost, Avg Latency, Parse Success %, Match Rate %, Avg Confidence
   - Use Case: Quick comparison to select best model
   - Key Insight: Balance cost vs accuracy vs speed

2. **Cost Trend (Hourly)**
   - Line chart showing cost over time per model
   - Use Case: Identify cost spikes and spending patterns
   - Action: Set alerts if costs exceed budget

---

## 💰 Page 2: Cost Analysis

**Purpose:** Deep dive into spending patterns and cost efficiency

### Visualizations:

1. **Cost Distribution Pie Chart**
   - Shows: Total cost breakdown by model
   - Key Insight: Which model is consuming budget
   - Expected: GPT OSS = $0, Claude Haiku < Claude Sonnet

2. **Daily Cost by Model (Stacked Bar)**
   - Shows: Cost trends over last 7 days
   - Use Case: Identify daily spending patterns
   - Action: Adjust usage based on budget cycles

3. **Cost Efficiency Table**
   - Columns: Date, Model, Requests, Total Cost, Cost/Request, Input Tokens, Output Tokens
   - Key Metric: **Cost/Request** - Lower is better
   - Use Case: Calculate ROI per model

4. **Token Usage Trend**
   - Line chart showing input tokens over time
   - Use Case: Monitor prompt size consistency
   - Warning: Spikes may indicate data quality issues

### Key Questions Answered:
- Which model provides best cost/performance ratio?
- Are we staying within daily/weekly budget?
- Is token usage consistent or growing?
- What's the cost per successful match?

---

## 🎯 Page 3: Match Quality

**Purpose:** Track matching accuracy and identify problematic items

### Visualizations:

1. **JSON Parse Success by Model**
   - Stacked bar chart: Success (green) vs Failure (red)
   - Target: 95%+ parse success rate
   - Action: If <90%, check prompt formatting

2. **Match Status Distribution**
   - Shows: matched, no_match, error, parse_error breakdown
   - Target: High "matched" proportion
   - Warning: Many "parse_error" = LLM formatting issues

3. **Average Match Confidence Over Time**
   - Line chart per model showing confidence trends
   - Target: Confidence > 0.85 for production use
   - Insight: Declining confidence = data quality issue

4. **⚠️ Problematic Items Table**
   - Lists: Products with parse failures or consistent no-matches
   - Columns: Product Name, Total Attempts, Parse Failures, No Matches, Avg Confidence, Cost Wasted
   - Action Items:
     - High parse failures → Review candidate data quality
     - All no-matches → Product not in candidate pool
     - High cost wasted → Remove from matching pipeline

### Key Questions Answered:
- Which model has best Thai language accuracy?
- Are there products that consistently fail to match?
- Is confidence score improving over time?
- How much cost is wasted on failed matches?

---

## ⚡ Page 4: Performance

**Purpose:** Monitor latency, throughput, and system health

### Visualizations:

1. **Latency Distribution (Box Plot)**
   - Shows: Min, P25, Median, P75, Max latency per model
   - Target: Median < 2000ms for Claude Haiku
   - Warning: Large P95-P50 gap = inconsistent performance

2. **Average Latency Trend (Hourly)**
   - Line chart showing latency over time
   - Use Case: Detect performance degradation
   - Action: If sustained spike, check Databricks capacity

3. **Request Volume (Requests/Hour)**
   - Line chart showing throughput
   - Use Case: Plan rate limits and capacity
   - Key Insight: Peak hours for model usage

### Key Questions Answered:
- Which model is fastest for Thai products?
- Are we approaching rate limits during peak hours?
- Is performance stable or degrading?
- What's P95 latency for SLA planning?

### Rate Limit Reference:
- **Claude Haiku/Sonnet:** 60 QPM endpoint, 15 QPM per user
- **GPT OSS 120B:** 120 QPM endpoint, 30 QPM per user

---

## 🚨 Page 5: Errors & Issues

**Purpose:** Identify and troubleshoot failures

### Visualizations:

1. **Error Distribution Pie Chart**
   - Shows: parse_error, error, no_match, blocked_by_guardrail
   - Target: <5% total errors
   - Action: Drill into specific error types

2. **Errors by Model (Stacked Bar)**
   - Compare error rates across models
   - Use Case: Identify most reliable model
   - Key Insight: GPT OSS may have more parse errors

3. **Error Details Table**
   - Columns: Model, Error Type, Count, Items Affected, Guardrail, Error Preview
   - Use Case: Root cause analysis
   - Action Items:
     - Many guardrail blocks → Review PII patterns
     - Parse errors → Check LLM response format
     - Status code errors → Check endpoint availability

4. **🔥 Recent Errors (Last 50)**
   - Real-time error log with timestamps
   - Columns: Time, Model, Item, Status, Error Message
   - Use Case: Immediate troubleshooting
   - Action: Investigate patterns in error messages

### Key Questions Answered:
- What's the failure rate per model?
- Are errors concentrated on specific products?
- Are guardrails blocking legitimate requests?
- What are the most common error messages?

---

## How to Use This Dashboard

### For Stakeholders (Weekly Review):
1. Open **Executive Summary** page
2. Check **Total Cost** KPI - Compare to budget
3. Review **3-Model Comparison Table** - Validate model selection
4. Check **Cost Trend** - Ensure spending is controlled

### For Data Scientists (Daily Monitoring):
1. **Match Quality** page - Verify accuracy metrics
   - Parse success rate > 95%
   - Average confidence > 0.85
   - Check problematic items list
2. **Performance** page - Monitor latency
   - Median latency stable
   - No rate limit warnings
3. **Errors** page - Address failures
   - Investigate recent errors
   - Fix problematic items

### For Engineers (Troubleshooting):
1. **Errors & Issues** page - Real-time debugging
   - Check recent errors table
   - Identify patterns in error messages
   - Review guardrail blocks
2. **Cost Analysis** page - Validate logging
   - Ensure all requests are logged
   - Token counts look reasonable
   - Cost calculations accurate

---

## Alert Thresholds (Recommended)

### 🚨 Critical Alerts:
- **Total Cost > $5/day** - Budget exceeded
- **Parse Success Rate < 80%** - Major quality issue
- **Error Rate > 10%** - System degradation

### ⚠️ Warning Alerts:
- **Avg Latency > 3000ms** - Performance degradation
- **Cost/Request increasing trend** - Efficiency dropping
- **Confidence Score < 0.7** - Low match quality

### 📊 Monitoring Alerts:
- **Token usage spike (>2x avg)** - Data quality check needed
- **No matches increasing** - Candidate pool review
- **Guardrail blocks > 5%** - Review patterns

---

## Datasource Queries

All queries use last 7 days window: `WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS`

### Key Datasets:
1. **inference_data:** Raw inference table (all fields)
2. **cost_summary:** Aggregated cost metrics by model/date
3. **match_quality:** Accuracy and confidence metrics
4. **performance_trends:** Latency and throughput over time
5. **problematic_items:** Products with consistent failures
6. **model_comparison:** Side-by-side model metrics
7. **hourly_metrics:** Time-series data for trend analysis
8. **error_analysis:** Failure patterns and diagnostics

---

## Next Steps

1. **Open Dashboard:** Navigate to the dashboard in Databricks Lakeview
2. **Run Notebook:** Execute `/Workspace/AI Factory/match_freshfood/test-guardrails-aigateway-setup/2-test-all-three-models-comparison`
3. **Wait 5 minutes:** Let data populate the inference table
4. **Refresh Dashboard:** Click refresh to see live data
5. **Explore Pages:** Navigate through all 5 pages
6. **Set Up Alerts:** Configure email alerts for critical thresholds

---

## Troubleshooting

### Dashboard shows "No data":
- Check inference table has data: `SELECT COUNT(*) FROM dev.t4_aa_items_mapping.inference_table_payload`
- Verify date filter: Ensure data exists in last 7 days
- Run notebook to generate test data

### Parse success rate very low:
- Check **Errors & Issues** page for specific error messages
- Run DIAGNOSE-parse-errors notebook
- Review raw LLM responses in inference table

### Cost unexpectedly high:
- Check **Cost Analysis** → Token Usage Trend for spikes
- Review **Problematic Items** → High cost products
- Verify guardrails are working (MAX_INPUT_CHARS, MAX_OUTPUT_TOKENS)

### Model comparison missing data:
- Ensure all 3 endpoints have been tested
- Check endpoint names match: `databricks-claude-haiku-4-5`, `databricks-gpt-oss-120b`, `databricks-claude-sonnet-4-5`
- Verify date filter includes recent test runs

---

## Enhanced Schema Reference

**24 Fields logged per request:**

**Core Identifiers:**
- databricks_request_id, timestamp_ms, date, endpoint_name, model_name

**Business Context:**
- source_item_id, source_item_name, candidate_count

**Match Results (CRITICAL):**
- matched_product_id, match_confidence, match_status, json_parse_success

**Performance:**
- status_code, execution_time_ms

**Tokens:**
- input_tokens, output_tokens, total_tokens

**Model Config:**
- temperature, max_tokens_requested

**Cost (CRITICAL):**
- estimated_cost_usd (auto-calculated based on endpoint pricing)

**Guardrails:**
- guardrail_triggered

**Raw Data:**
- request, response, error

---

## Support

For issues or questions:
1. Check **Errors & Issues** page for recent failures
2. Review **Match Quality** → Problematic Items
3. Query inference table directly for detailed debugging
4. Run DIAGNOSE-parse-errors notebook for parse issues

**Dashboard Version:** 2.0 (Enhanced with 24-field schema)
**Last Updated:** 2026-01-28
