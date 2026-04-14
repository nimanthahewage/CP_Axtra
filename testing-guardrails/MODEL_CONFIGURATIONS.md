# Databricks Foundation Model API - Configuration & Rate Limits

**Date:** 21 January 2026  
**Workspace:** adb-7239123691674759.19.azuredatabricks.net (Azure)  
**Platform:** Databricks Foundation Model APIs (Pay-per-token)

---

## Recommended Models for Thai Product Matching

### 1. Claude Haiku 4.5 (Primary - Speed + Thai Language)
- **Endpoint Name:** `databricks-claude-haiku-4-5`
- **Model ID:** `system.ai.databricks-claude-haiku-4-5`
- **Status:** READY ✓
- **Task Type:** `llm/v1/chat`

**Rate Limits (Enterprise Tier):**
- **Input Tokens Per Minute (ITPM):** 50,000
- **Output Tokens Per Minute (OTPM):** 5,000
- **Queries Per Hour (QPH):** Not specified (no hard limit)
- **Max Output Tokens:** No specific limit documented

**Pricing (Estimated):**
- ~$0.25 per 1M input tokens
- ~$1.25 per 1M output tokens

**Best For:**
- Thai language product matching
- Fast responses (1-2 seconds)
- High-volume production workloads
- Cost-effective multilingual support

---

### 2. GPT OSS 120B (Open-Source Alternative)
- **Endpoint Name:** `databricks-gpt-oss-120b`
- **Model ID:** `system.ai.gpt-oss-120b`
- **Status:** READY ✓
- **Task Type:** `llm/v1/chat`

**Rate Limits (Enterprise Tier):**
- **Input Tokens Per Minute (ITPM):** 200,000
- **Output Tokens Per Minute (OTPM):** 10,000
- **Queries Per Hour (QPH):** Not specified (no hard limit)
- **Max Output Tokens (Provisioned):** 25,000 per request

**Pricing (Estimated):**
- Free/very low cost (open-source model)
- Pay only for infrastructure usage

**Best For:**
- Cost-effective alternative
- High throughput requirements (4x more tokens than Claude)
- Testing multilingual capabilities
- Commercial-free deployment option

---

### 3. Claude Sonnet 4.5 (Accuracy Baseline)
- **Endpoint Name:** `databricks-claude-sonnet-4-5`
- **Model ID:** `system.ai.databricks-claude-sonnet-4-5`
- **Status:** READY ✓
- **Task Type:** `llm/v1/chat`

**Rate Limits (Enterprise Tier):**
- **Input Tokens Per Minute (ITPM):** 50,000
- **Output Tokens Per Minute (OTPM):** 5,000
- **Queries Per Hour (QPH):** Not specified (no hard limit)
- **Max Output Tokens:** Default 1,000 (MUST specify max_tokens explicitly)

**Pricing (Estimated):**
- ~$3.00 per 1M input tokens
- ~$15.00 per 1M output tokens

**Best For:**
- Highest accuracy Thai language understanding
- Complex product matching logic
- Reference baseline for accuracy comparisons
- Cases where accuracy > cost

---

### 4. Llama 3.3 70B Instruct (Current Testing Model)
- **Endpoint Name:** `databricks-meta-llama-3-3-70b-instruct`
- **Model ID:** `system.ai.llama_v3_3_70b_instruct`
- **Status:** READY ✓
- **Task Type:** `llm/v1/chat`

**Rate Limits (Enterprise Tier):**
- **Input Tokens Per Minute (ITPM):** 200,000
- **Output Tokens Per Minute (OTPM):** 10,000
- **Queries Per Hour (QPH):** 2,400
- **Max Output Tokens (Provisioned):** 8,192 per request

**Pricing (Estimated):**
- ~$0.001 per 1K tokens (both input/output)
- Very cost-effective

**Known Limitation:**
- Weak Thai language support (primarily English-trained)
- NOT recommended for Thai product matching

---

## Global Rate Limits (All Models)

### Workspace-Level Limits:
- **Max Queries Per Second (QPS):** 200 per workspace
- **Payload Size:** 4 MB per request (Foundation Models)
- **Request/Response Logging:** Only requests <1 MB are logged
- **Max Execution Duration:** 297 seconds per request

### Rate Limit Tracking:
Rate limits use a **sliding window token bucket algorithm** with:
- Burst capacity for short traffic spikes
- Pre-admission validation (rejects before processing if limits exceeded)
- Credit-back system (unused reserved tokens returned immediately)

---

## Rate Limit Enforcement Details

### How Token Limits Work:

1. **Input Token Counting:**
   - Counted from actual prompt at request time
   - Checked against ITPM limit

2. **Output Token Reservation:**
   - If you specify `max_tokens`, system reserves that capacity
   - Pre-admission check: Rejects with 429 if reservation would exceed OTPM
   - After response: Unused tokens credited back immediately

3. **Most Restrictive Rule Applies:**
   - Rate limited if ANY limit exceeded (ITPM, OTPM, or QPH)
   - 429 error returned with specific limit details

### Example Rate Limit Error Response:
```json
{
  "error": {
    "message": "Rate limit exceeded: ITPM limit of 200,000 tokens reached",
    "type": "rate_limit_exceeded",
    "code": 429,
    "limit_type": "input_tokens_per_minute",
    "limit": 200000,
    "current": 200150,
    "retry_after": 15
  }
}
```

---

## Configuration Instructions

### Step 1: Update Endpoint Name
In your notebook, change the `ENDPOINT_NAME` variable:

```python
# Option 1: Claude Haiku 4.5 (Recommended for Thai + Speed)
ENDPOINT_NAME = "databricks-claude-haiku-4-5"

# Option 2: GPT OSS 120B (Open-source alternative)
ENDPOINT_NAME = "databricks-gpt-oss-120b"

# Option 3: Claude Sonnet 4.5 (Highest accuracy)
ENDPOINT_NAME = "databricks-claude-sonnet-4-5"

# Option 4: Current Llama 70B (Testing only - weak Thai support)
ENDPOINT_NAME = "databricks-meta-llama-3-3-70b-instruct"
```

### Step 2: Update Cost Calculation
Update the cost calculation based on your selected model:

```python
# Claude Haiku 4.5 pricing
input_cost = prompt_tokens * 0.25 / 1_000_000  # $0.25 per 1M tokens
output_cost = completion_tokens * 1.25 / 1_000_000  # $1.25 per 1M tokens
total_cost = input_cost + output_cost

# GPT OSS 120B pricing (minimal infrastructure cost)
total_cost = (prompt_tokens + completion_tokens) * 0.0001 / 1000  # Very low cost

# Claude Sonnet 4.5 pricing
input_cost = prompt_tokens * 3.00 / 1_000_000  # $3.00 per 1M tokens
output_cost = completion_tokens * 15.00 / 1_000_000  # $15.00 per 1M tokens
total_cost = input_cost + output_cost

# Llama 3.3 70B pricing (current)
total_cost = (prompt_tokens + completion_tokens) * 0.001 / 1000  # $0.000001 per token
```

### Step 3: Add Rate Limit Handling (Recommended)
Add exponential backoff retry logic:

```python
import time
import random

def retry_with_exponential_backoff(func, max_retries=5):
    """Retry function with exponential backoff on rate limit errors"""
    for attempt in range(max_retries):
        try:
            return func()
        except Exception as e:
            if "429" in str(e) or "rate_limit" in str(e).lower():
                if attempt < max_retries - 1:
                    wait_time = (2 ** attempt) + random.uniform(0, 1)
                    print(f"Rate limit hit. Retrying in {wait_time:.1f}s...")
                    time.sleep(wait_time)
                else:
                    raise Exception(f"Max retries ({max_retries}) exceeded")
            else:
                raise e

# Usage
response = retry_with_exponential_backoff(
    lambda: client.predict(endpoint=ENDPOINT_NAME, inputs=request_data)
)
```

### Step 4: Monitor Token Usage
Track token usage to avoid hitting limits:

```python
# Track usage per request
usage = response.get('usage', {})
print(f"Token usage: {usage.get('prompt_tokens')} input, {usage.get('completion_tokens')} output")

# Calculate % of rate limit used
ITPM_LIMIT = 50000  # For Claude models
OTPM_LIMIT = 5000   # For Claude models

input_pct = (usage.get('prompt_tokens', 0) / ITPM_LIMIT) * 100
output_pct = (usage.get('completion_tokens', 0) / OTPM_LIMIT) * 100

if input_pct > 80 or output_pct > 80:
    print("WARNING: Approaching rate limits!")
```

---

## Best Practices for Thai Product Matching

### 1. Model Selection Strategy
- **Start with:** Claude Haiku 4.5 (fast + Thai support)
- **Test against:** GPT OSS 120B (cost-effective alternative)
- **Accuracy baseline:** Claude Sonnet 4.5 (if Haiku accuracy insufficient)
- **Avoid:** Llama 70B (weak Thai language support)

### 2. Optimize Token Usage
- **Minimize prompt length:** Remove unnecessary context
- **Use concise instructions:** "Match product A to candidates" vs lengthy explanations
- **Limit output:** Set `max_tokens=300` for JSON responses
- **Batch efficiently:** Process multiple items but stay within rate limits

### 3. Handle Rate Limits
- **Implement retry logic:** Exponential backoff on 429 errors
- **Monitor token consumption:** Track ITPM/OTPM usage
- **Distribute requests:** Avoid bursts, spread load over time
- **Use appropriate model:** Higher limits for GPT OSS/Llama (200K ITPM vs 50K for Claude)

### 4. Inference Table Logging
- **Manual logging required:** Pay-per-token endpoints don't auto-log
- **Single unified table:** Use same table for all models (easier comparison)
- **Track endpoint_name:** Distinguish which model generated each response
- **Monitor latency:** Compare speed across models

---

## Production Considerations

### When to Switch to Provisioned Throughput:
If you need:
- **Higher throughput:** >200K ITPM consistently
- **Guaranteed latency:** SLA-backed performance
- **Custom models:** Fine-tuned on proprietary data
- **Compliance:** HIPAA or other certifications

Provisioned throughput provides:
- No TPM restrictions (capacity-based)
- Up to 200 QPS per workspace
- Predictable costs (per-hour pricing)
- Dedicated resources

### Inference Table Benefits:
- Query historical requests for debugging
- Analyze token usage patterns over time
- Compare model performance (latency, accuracy)
- Calculate actual costs per product
- Monitor error rates and failure patterns

---

## Comparison Summary

| Model | ITPM | OTPM | Speed | Thai Support | Cost/1M tokens | Best Use Case |
|-------|------|------|-------|--------------|----------------|---------------|
| **Claude Haiku 4.5** | 50K | 5K | ⚡⚡⚡ Fast | ✓✓✓ Excellent | $0.25-$1.25 | **Production primary** |
| **GPT OSS 120B** | 200K | 10K | ⚡⚡ Medium | ? Unknown | ~$0.00 | Open-source alternative |
| **Claude Sonnet 4.5** | 50K | 5K | ⚡ Slower | ✓✓✓ Excellent | $3.00-$15.00 | Accuracy baseline |
| **Llama 70B** | 200K | 10K | ⚡⚡ Medium | ✗ Weak | $0.001 | NOT for Thai |

---

## Next Steps

1. **Test Claude Haiku 4.5:**
   - Update `ENDPOINT_NAME` to `databricks-claude-haiku-4-5`
   - Run Cell 4 with Thai product data
   - Measure latency and accuracy

2. **Test GPT OSS 120B:**
   - Switch to `databricks-gpt-oss-120b`
   - Compare accuracy vs Claude on same Thai products
   - Evaluate cost savings

3. **Create 3-Model Comparison:**
   - Run same Thai products through all 3 models
   - Track: latency, accuracy, cost, JSON compliance
   - Make data-driven model selection

4. **Monitor Production Usage:**
   - Query inference table daily
   - Set up alerts for rate limit warnings (>80% usage)
   - Track cost per accurate match (not just cost per token)

---

## CLI Commands Reference

```bash
# List all available endpoints
databricks serving-endpoints list -o json | jq '.[] | .name'

# Get specific endpoint details
databricks serving-endpoints get "databricks-claude-haiku-4-5" -o json

# Check inference table status
databricks tables get "dev.t4_aa_items_mapping.llama_inference_table_payload" -o json

# Query recent inference logs
spark.sql("""
    SELECT endpoint_name, COUNT(*) as requests, AVG(execution_time_ms) as avg_latency
    FROM dev.t4_aa_items_mapping.llama_inference_table_payload
    WHERE date >= CURRENT_DATE() - INTERVAL 1 DAY
    GROUP BY endpoint_name
""").show()
```

---

**Documentation Sources:**
- [Foundation Model APIs Overview](https://docs.databricks.com/en/machine-learning/foundation-model-apis/index.html)
- [Rate Limits and Quotas](https://docs.databricks.com/en/machine-learning/foundation-model-apis/limits.html)
- [Model Serving Limits](https://docs.databricks.com/en/machine-learning/model-serving/model-serving-limits.html)
