# MLflow KPI Enhancement Recommendations for LLM Product Matching

## Current Implementation Analysis

### ✅ **Already Implemented:**

#### **Performance Metrics:**
- `total_runtime_seconds` - Total execution time
- `avg_latency_ms`, `median_latency_ms`, `min_latency_ms`, `max_latency_ms` - Latency distribution
- `total_items_processed` - Volume tracking

#### **Quality Metrics:**
- `success_rate_percent` - Overall success rate (100% in first run)
- `success_count` - Number of successful matches
- `parse_failure_rate_percent` - JSON parsing failures
- `avg_confidence`, `median_confidence`, `min_confidence`, `max_confidence` - Confidence score distribution

#### **Cost Metrics:**
- `total_cost_usd` - Total API cost ($0.011)
- `total_tokens` - Token consumption (30,450 tokens)

#### **Configuration Parameters:**
- LLM model, temperature, max_tokens, top_p
- Guardrails configuration
- Data sources and output tables

---

## 🎯 **Recommended Additional KPIs**

### **1. Match Quality Metrics** (CRITICAL for Product Matching)

#### **A. Confidence Distribution Quartiles**
```python
mlflow.log_metrics({
    "confidence_q1": np.percentile(confidences, 25),  # 25th percentile
    "confidence_q3": np.percentile(confidences, 75),  # 75th percentile
    "confidence_iqr": np.percentile(confidences, 75) - np.percentile(confidences, 25),
    "confidence_variance": np.var(confidences),
})
```
**Why:** Understand confidence spread - tight distribution = consistent matching

#### **B. High-Confidence Match Rate**
```python
high_confidence_matches = [c for c in confidences if c >= 0.8]
mlflow.log_metrics({
    "high_confidence_rate_percent": len(high_confidence_matches) / len(confidences) * 100,
    "high_confidence_count": len(high_confidence_matches),
    "low_confidence_rate_percent": len([c for c in confidences if c < 0.5]) / len(confidences) * 100,
})
```
**Why:** Track what % of matches are "strong" vs "weak" - critical for business decisions

#### **C. No-Match Rate**
```python
no_matches = [r for r in matching_results if r['matched_id'] is None]
mlflow.log_metrics({
    "no_match_count": len(no_matches),
    "no_match_rate_percent": len(no_matches) / len(matching_results) * 100,
    "match_found_rate_percent": 100 - (len(no_matches) / len(matching_results) * 100),
})
```
**Why:** Track how often LLM can't find a match - important for coverage analysis

---

### **2. Efficiency Metrics**

#### **A. Throughput**
```python
mlflow.log_metrics({
    "items_per_second": len(matching_results) / elapsed_time_total,
    "items_per_minute": len(matching_results) / (elapsed_time_total / 60),
    "avg_seconds_per_item": elapsed_time_total / len(matching_results),
})
```
**Why:** Compare efficiency across models (Haiku vs Sonnet vs Llama)

#### **B. Token Efficiency**
```python
mlflow.log_metrics({
    "avg_tokens_per_item": total_tokens / len(matching_results),
    "input_tokens_ratio": input_tokens / total_tokens if total_tokens > 0 else 0,
    "output_tokens_ratio": output_tokens / total_tokens if total_tokens > 0 else 0,
    "tokens_per_dollar": total_tokens / total_cost if total_cost > 0 else 0,
})
```
**Why:** Optimize prompt efficiency - less tokens = lower cost

#### **C. Cost Per Match**
```python
successful_matches = len([r for r in matching_results if r['matched_id'] is not None])
mlflow.log_metrics({
    "cost_per_successful_match_usd": total_cost / successful_matches if successful_matches > 0 else 0,
    "cost_per_item_cents": (total_cost / len(matching_results)) * 100,
    "projected_cost_100k_items_usd": (total_cost / len(matching_results)) * 100000,
})
```
**Why:** ROI calculation - justify model selection (Haiku vs Sonnet)

---

### **3. Error Analysis Metrics**

#### **A. Error Type Breakdown**
```python
mlflow.log_metrics({
    "guardrail_block_rate_percent": (guardrail_blocks / len(matching_results)) * 100,
    "api_error_rate_percent": (errors / len(matching_results)) * 100,
    "timeout_count": timeout_errors,  # Track separately
    "retry_count": total_retries,
})
```
**Why:** Identify failure patterns - API issues vs guardrail issues

#### **B. Latency Outliers**
```python
p95_latency = np.percentile(latencies, 95)
p99_latency = np.percentile(latencies, 99)
outliers = [l for l in latencies if l > p95_latency * 2]

mlflow.log_metrics({
    "latency_p95_ms": p95_latency,
    "latency_p99_ms": p99_latency,
    "latency_std_ms": np.std(latencies),
    "outlier_count": len(outliers),
    "outlier_rate_percent": len(outliers) / len(latencies) * 100,
})
```
**Why:** Identify slow requests that need investigation

---

### **4. Business Value Metrics**

#### **A. Candidate Utilization**
```python
# From candidate table
avg_candidates_per_item = df_candidates.groupBy("item_id").count().avg()
mlflow.log_metrics({
    "avg_candidates_considered": avg_candidates_per_item,
    "candidate_utilization_rate": 1.0 / avg_candidates_per_item if avg_candidates_per_item > 0 else 0,
})
```
**Why:** How many candidates does LLM review before deciding? Optimize retrieval

#### **B. Match Position Analysis**
```python
# Where in the candidate list did LLM find the match?
match_positions = []  # 1-10 based on rerank_score order
mlflow.log_metrics({
    "avg_match_position": np.mean(match_positions),
    "matches_from_top3_percent": len([p for p in match_positions if p <= 3]) / len(match_positions) * 100,
    "matches_from_bottom_half_percent": len([p for p in match_positions if p > 5]) / len(match_positions) * 100,
})
```
**Why:** Validate vector search quality - are matches at top or bottom of candidates?

#### **C. Coverage Metrics**
```python
# % of source items that got matches
mlflow.log_metrics({
    "source_coverage_percent": (successful_matches / total_source_items) * 100,
    "competitor_items_matched_count": df_results.select("matched_id").distinct().count(),
    "competitor_coverage_percent": (matched_competitors / total_competitors) * 100,
})
```
**Why:** Business impact - how much of catalog is matched?

---

### **5. Model Comparison Metrics**

#### **A. Prompt Token Usage**
```python
mlflow.log_metrics({
    "avg_prompt_length_chars": np.mean(prompt_lengths),
    "avg_system_instruction_tokens": system_instruction_tokens,
    "avg_user_message_tokens": np.mean(user_message_tokens),
})
```
**Why:** Compare prompt efficiency across experiments

#### **B. Response Quality**
```python
mlflow.log_metrics({
    "avg_response_length_chars": np.mean(response_lengths),
    "avg_reason_length_chars": np.mean(reason_lengths),
    "json_parse_success_rate": parse_success_count / total_responses * 100,
})
```
**Why:** Track how verbose different models are

---

### **6. Time-Based Metrics** (for Production Monitoring)

#### **A. Processing Time Distribution**
```python
# Log as histogram or distribution
import matplotlib.pyplot as plt
fig, ax = plt.subplots()
ax.hist(latencies, bins=30)
ax.set_xlabel('Latency (ms)')
ax.set_ylabel('Frequency')
mlflow.log_figure(fig, "latency_distribution.png")
```
**Why:** Visualize performance patterns

#### **B. Time Series Metrics**
```python
# For production: log metrics over time
mlflow.log_metrics({
    "avg_latency_last_100": np.mean(latencies[-100:]),
    "success_rate_last_100": success_rate_rolling,
}, step=batch_number)
```
**Why:** Detect model drift or API degradation over time

---

### **7. Comparison Metrics** (A/B Testing)

#### **A. Model Comparison Tags**
```python
mlflow.set_tags({
    "experiment_type": "model_comparison",  # vs "baseline", "optimization"
    "prompt_version": "v2_with_examples",
    "data_subset": "fresh_food_only",
    "hypothesis": "Claude Haiku cheaper than Sonnet with similar quality",
})
```
**Why:** Organize experiments for easy filtering

#### **B. Winner Selection Metrics**
```python
# Cost-Quality Score
quality_score = success_rate * avg_confidence
cost_quality_ratio = quality_score / (total_cost * 1000)  # Quality per $0.001

mlflow.log_metrics({
    "quality_score": quality_score,
    "cost_quality_ratio": cost_quality_ratio,
    "efficiency_score": (success_rate * items_per_second) / total_cost,
})
```
**Why:** Objective scoring for model selection

---

## 🎯 **Priority Implementation Roadmap**

### **Phase 1: Critical Business Metrics (IMPLEMENT NOW)**

1. ✅ **High-Confidence Match Rate**
   - Critical for business decisions
   - Easy to implement
   ```python
   high_conf_rate = len([c for c in confidences if c >= 0.8]) / len(confidences) * 100
   mlflow.log_metric("high_confidence_match_rate_percent", high_conf_rate)
   ```

2. ✅ **No-Match Rate**
   - Shows coverage gaps
   ```python
   no_match_rate = len([r for r in results if r['matched_id'] is None]) / len(results) * 100
   mlflow.log_metric("no_match_rate_percent", no_match_rate)
   ```

3. ✅ **Cost Per Successful Match**
   - ROI metric for stakeholders
   ```python
   successful = len([r for r in results if r['matched_id'] is not None])
   mlflow.log_metric("cost_per_successful_match_usd", total_cost / successful)
   ```

### **Phase 2: Optimization Metrics (NEXT SPRINT)**

4. **Match Position Analysis**
   - Validates retrieval quality
   
5. **Token Efficiency Metrics**
   - Optimize prompt costs

6. **Latency Percentiles (p95, p99)**
   - SLA monitoring

### **Phase 3: Advanced Analytics (FUTURE)**

7. **Confidence Distribution Histograms**
   - Visual analysis in MLflow

8. **Time Series Metrics**
   - Production drift detection

9. **A/B Test Comparison Scores**
   - Automated winner selection

---

## 📊 **Example Enhanced Implementation**

```python
# After processing all items
elapsed_time_total = time.time() - start_time_total

# Separate matches by confidence
high_conf_matches = [c for c in confidences if c >= 0.8]
medium_conf_matches = [c for c in confidences if 0.5 <= c < 0.8]
low_conf_matches = [c for c in confidences if c < 0.5]
no_matches = [r for r in matching_results if r['matched_id'] is None]
successful_matches = [r for r in matching_results if r['matched_id'] is not None]

# Calculate enhanced metrics
enhanced_metrics = {
    # Existing metrics (keep all current ones)
    "total_items_processed": len(matching_results),
    "total_runtime_seconds": elapsed_time_total,
    # ... existing metrics ...
    
    # NEW: Match Quality Metrics
    "high_confidence_rate_percent": len(high_conf_matches) / len(confidences) * 100 if confidences else 0,
    "high_confidence_count": len(high_conf_matches),
    "medium_confidence_rate_percent": len(medium_conf_matches) / len(confidences) * 100 if confidences else 0,
    "low_confidence_rate_percent": len(low_conf_matches) / len(confidences) * 100 if confidences else 0,
    "no_match_rate_percent": len(no_matches) / len(matching_results) * 100,
    "no_match_count": len(no_matches),
    "match_found_rate_percent": len(successful_matches) / len(matching_results) * 100,
    
    # NEW: Confidence Distribution
    "confidence_q1": np.percentile(confidences, 25) if confidences else 0,
    "confidence_q3": np.percentile(confidences, 75) if confidences else 0,
    "confidence_iqr": np.percentile(confidences, 75) - np.percentile(confidences, 25) if confidences else 0,
    "confidence_variance": np.var(confidences) if confidences else 0,
    
    # NEW: Efficiency Metrics
    "items_per_second": len(matching_results) / elapsed_time_total if elapsed_time_total > 0 else 0,
    "avg_seconds_per_item": elapsed_time_total / len(matching_results) if matching_results else 0,
    
    # NEW: Cost Metrics
    "cost_per_successful_match_usd": total_cost / len(successful_matches) if successful_matches else 0,
    "cost_per_item_cents": (total_cost / len(matching_results)) * 100 if matching_results else 0,
    "projected_cost_100k_items_usd": (total_cost / len(matching_results)) * 100000 if matching_results else 0,
    
    # NEW: Token Efficiency
    "avg_tokens_per_item": total_tokens / len(matching_results) if matching_results else 0,
    "tokens_per_dollar": total_tokens / total_cost if total_cost > 0 else 0,
    
    # NEW: Latency Percentiles
    "latency_p95_ms": np.percentile(latencies, 95) if latencies else 0,
    "latency_p99_ms": np.percentile(latencies, 99) if latencies else 0,
    "latency_std_ms": np.std(latencies) if latencies else 0,
    
    # NEW: Error Analysis
    "guardrail_block_rate_percent": (guardrail_blocks / len(matching_results)) * 100,
    "api_error_rate_percent": (errors / len(matching_results)) * 100,
}

mlflow.log_metrics(enhanced_metrics)

# Enhanced tags
mlflow.set_tags({
    "stage": "testing",
    "model_provider": ENDPOINT_KEY,
    "guardrails": "enabled",
    "data_source": "makro_lotuss",
    "confidence_threshold": "0.8",  # NEW
    "prompt_version": "v1_basic",  # NEW
    "experiment_type": "baseline",  # NEW
})
```

---

## 🎯 **Expected Business Impact**

### **Current Baseline (from first run):**
- Success Rate: 100%
- Avg Confidence: 0.67
- Cost: $0.011 for 10 items ($0.0011/item)
- Latency: ~2.3s median

### **With Enhanced Metrics, You Can:**

1. **Compare Models Objectively:**
   ```
   Claude Haiku: $0.0011/match, 67% confidence, 100% success
   Claude Sonnet: $0.0035/match, 85% confidence, 100% success
   → Decision: Haiku = 70% cost savings for 18% confidence drop
   ```

2. **Optimize Prompts:**
   ```
   Prompt v1: 3,045 tokens/item
   Prompt v2: 1,850 tokens/item (39% reduction)
   → 39% cost savings with same quality
   ```

3. **Set Quality Thresholds:**
   ```
   High confidence (≥0.8): 30% of matches → Auto-approve
   Medium confidence (0.5-0.8): 50% → Human review
   Low confidence (<0.5): 20% → Reject or re-process
   ```

4. **Production SLA Monitoring:**
   ```
   Alert: p95 latency > 5 seconds
   Alert: Success rate < 95%
   Alert: Cost > $150/day
   ```

---

## 🚀 **Quick Win: Implement Top 3 Metrics Now**

Add to your notebook after the existing MLflow metrics logging:

```python
# Quick enhancement - add after existing mlflow.log_metrics()
quick_wins = {
    "high_confidence_rate_percent": len([c for c in confidences if c >= 0.8]) / len(confidences) * 100 if confidences else 0,
    "no_match_rate_percent": len([r for r in matching_results if r['matched_id'] is None]) / len(matching_results) * 100,
    "cost_per_successful_match_usd": total_cost / len([r for r in matching_results if r['matched_id'] is not None]) if any(r['matched_id'] for r in matching_results) else 0,
}
mlflow.log_metrics(quick_wins)
```

**Impact:** 3 critical business metrics in 3 lines of code!

---

## Summary

**Current State:** ✅ Good foundation (13 metrics logged)

**Recommended Additions:** 🎯 20+ new metrics across 6 categories

**Priority Focus:**
1. Match quality (high/low confidence rates)
2. Cost efficiency (per successful match)
3. Coverage (no-match rate)

**ROI:** Better model selection → 30-70% cost savings with maintained quality
