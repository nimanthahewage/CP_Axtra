# 🔍 Architecture Analysis: Product Matching vs Customer-Facing LLM Use Cases

**Date:** January 14, 2026  
**Project:** CP-Axtra Item Mapping - AI Gateway Architecture Design

---

## 🎯 Executive Summary

After analyzing the extracted code and comparing with Databricks AI Gateway architecture for customer-facing use cases, **there are critical differences** in requirements. The current images show architecture for **real-time, customer-facing chatbots**, but CP-Axtra's product matching is a **batch, internal analytics workload** with fundamentally different needs.

### Key Finding
**⚠️ The standard AI Gateway architecture shown in your images is OVER-ENGINEERED for this use case.**

---

## 📊 Use Case Comparison

### Your Images Show: Customer-Facing LLM Architecture
```
┌─────────────────────────────────────────────────────────┐
│  CUSTOMER-FACING USE CASE (Real-time Chatbot)           │
├─────────────────────────────────────────────────────────┤
│  • User query → AI Gateway → LLM → Response             │
│  • Latency: <2 seconds critical                         │
│  • Volume: 1000s requests/minute (peak)                 │
│  • Uptime: 99.95% required                              │
│  • Security: PII exposure to end-users                  │
│  • Compliance: PDPA strict enforcement                  │
│  • Cost: Per-request, unpredictable spikes              │
└─────────────────────────────────────────────────────────┘
```

### Your Code Shows: Product Matching Use Case
```
┌─────────────────────────────────────────────────────────┐
│  PRODUCT MATCHING USE CASE (Batch Analytics)            │
├─────────────────────────────────────────────────────────┤
│  • Batch job → Retrieval → LLM ensemble → Results       │
│  • Latency: Minutes/hours acceptable                    │
│  • Volume: 10,000s items, but ONCE per day/week         │
│  • Uptime: Best-effort, can retry                       │
│  • Security: Internal data, no customer PII             │
│  • Compliance: Lower risk (no customer data)            │
│  • Cost: Predictable, budget-able                       │
└─────────────────────────────────────────────────────────┘
```

---

## 🏗️ Architecture Comparison

### ❌ WHAT YOU DON'T NEED (From Standard AI Gateway)

Based on your code analysis, here's what's unnecessary:

#### 1. **Real-Time Inference Tables** ❌
```python
# Your images show: "Enable inference tables"
# Log all requests/responses to Delta tables in real-time

# YOUR REALITY (from code):
- Batch processing with checkpointing to CSV
- Process 10,000 items over hours, not seconds
- Already has checkpointing: checkpoint_every=50

# VERDICT: Don't need real-time inference tables
# ALTERNATIVE: Use existing checkpoint CSVs + batch summary logging
```

#### 2. **Sub-Second Latency Optimization** ❌
```python
# Your images show: Low-latency endpoints with fallbacks

# YOUR REALITY:
run_llm_matching(
    ...
    request_timeout: int = 60,  # 60 SECOND timeout acceptable!
    sleep_between_requests: float = 0.0,
    checkpoint_every: int = 100,  # Can checkpoint and resume
)

# VERDICT: Latency is NOT critical
# Takes minutes/hours to process full batch anyway
```

#### 3. **Traffic Splitting for A/B Testing** ❌
```python
# Your images show: 50% traffic to Model A, 50% to Model B

# YOUR REALITY:
# Already has offline evaluation with gold labels
# Ensemble voting across 3 models simultaneously
# No need for online A/B testing

# VERDICT: Use offline evaluation, not traffic splitting
```

#### 4. **Complex Fallback Logic** ❌
```python
# Your images show: Automatic failover across models

# YOUR REALITY:
# Checkpointing handles failures gracefully
# Can resume from checkpoint if one model fails
# Process is idempotent (can re-run safely)

# VERDICT: Simple retry + checkpoint resume is sufficient
```

#### 5. **Per-User Rate Limiting** ❌
```python
# Your images show: Rate limits per user

# YOUR REALITY:
# Single scheduled job (no users)
# Or small team of data scientists (5-10 people)
# No need for per-user quotas

# VERDICT: Only need per-endpoint rate limits (if any)
```

---

## ✅ WHAT YOU DO NEED (Simplified Architecture)

### Critical Requirements for Product Matching

#### 1. **Batch Processing Optimization** ✅
```python
# NEED: Efficient batch API calls
# YOUR CODE ALREADY SUPPORTS:
- Checkpoint/resume for long-running jobs
- Batch processing with pandas groupby
- Progress tracking with tqdm

# RECOMMENDED ENHANCEMENT:
- Add batch API support (10-100 items per call vs 1)
- Cost savings: 50% discount for batch endpoints
```

#### 2. **Cost Tracking & Budgeting** ✅
```python
# NEED: Track cost per matching run, not per request

# YOUR CODE ALREADY LOGS:
cost_usd = prompt_tokens * price_in + completion_tokens * price_out

# RECOMMENDED ENHANCEMENT:
- Aggregate cost per batch job
- Cost breakdown by category (fresh food, dry goods, etc.)
- Monthly budget alerts
```

#### 3. **Multi-Model Orchestration** ✅
```python
# NEED: Run 3 models in parallel or sequentially

# YOUR CODE ALREADY DOES:
models = [
    ("gpt4o", "openai", "gpt-4o"),
    ("llama70b", "together", "meta-llama/Llama-3.3-70B-Instruct-Turbo"),
    ("gemini25", "google", "gemini-2.5-flash"),
]

# RECOMMENDED:
- Keep this approach (works well)
- Add smart routing: simple queries → cheaper model
```

#### 4. **Embedding + Vector Search Integration** ✅
```python
# NEED: Tight integration between embeddings and vector search

# YOUR CODE USES:
- FAISS for fast retrieval (in-memory)
- Cross-encoder for reranking
- Then LLM for final decision

# RECOMMENDED MIGRATION:
- FAISS → Databricks Vector Search (persistent)
- Keep cross-encoder reranking
- Keep LLM ensemble
```

#### 5. **Experiment Tracking** ✅
```python
# NEED: Track different matching configurations

# YOUR CODE LACKS: MLflow integration

# RECOMMENDED:
- Log each batch run to MLflow
- Track: accuracy, cost, latency, # matches
- Compare runs easily
```

---

## 🎯 RECOMMENDED ARCHITECTURE FOR PRODUCT MATCHING

### Part 1: Data & Preprocessing Layer
```
┌────────────────────────────────────────────────────────┐
│  DELTA TABLES (Source Data)                            │
│  • catalog.schema.makro_items                          │
│  • catalog.schema.lotuss_items                         │
│  • catalog.schema.competitor_items                     │
│                                                         │
│  Refresh: Daily/Weekly batch                           │
└────────────┬───────────────────────────────────────────┘
             │
             ▼
┌────────────────────────────────────────────────────────┐
│  PREPROCESSING (clean_utils.py)                        │
│  • Remove Thai units, sizes, promotions                │
│  • Normalize text                                      │
│  • Store cleaned text in Delta                         │
└────────────┬───────────────────────────────────────────┘
             │
             ▼
┌────────────────────────────────────────────────────────┐
│  EMBEDDING GENERATION (embedding_utils.py)             │
│  • Model: multilingual-e5-small (384 dim)              │
│  • Batch process: 10,000 items in 10-20 minutes        │
│  • Store in Delta with Delta Sync                      │
└────────────┬───────────────────────────────────────────┘
             │
             ▼
┌────────────────────────────────────────────────────────┐
│  DATABRICKS VECTOR SEARCH                              │
│  • Auto-sync from Delta table (not FAISS!)             │
│  • Persistent, scalable to millions                    │
│  • Query time: <100ms per item                         │
└────────────────────────────────────────────────────────┘
```

### Part 2: Matching Pipeline (Simplified AI Gateway)
```
┌────────────────────────────────────────────────────────┐
│  DATABRICKS JOB (Scheduled or Manual)                  │
│  Runs: Daily/Weekly, not real-time                     │
└────────────┬───────────────────────────────────────────┘
             │
             ▼
┌────────────────────────────────────────────────────────┐
│  RETRIEVAL STAGE                                       │
│  • Vector Search: Top-20 candidates per item           │
│  • Cross-encoder reranking: Top-5 candidates           │
│  • Time: ~1 second per item                            │
└────────────┬───────────────────────────────────────────┘
             │
             ▼
┌────────────────────────────────────────────────────────┐
│  SIMPLIFIED AI GATEWAY                                 │
│  (Not the complex one from your images!)               │
│                                                         │
│  ┌──────────────────────────────────────────────────┐ │
│  │  Core Features ONLY:                             │ │
│  │  ✅ API Key Management (Databricks Secrets)      │ │
│  │  ✅ Cost Tracking (per batch, not per request)   │ │
│  │  ✅ Retry Logic (simple exponential backoff)     │ │
│  │  ✅ Checkpoint/Resume (already in your code)     │ │
│  │  ❌ Real-time logging (batch summary instead)    │ │
│  │  ❌ Traffic splitting (use offline eval)         │ │
│  │  ❌ Per-user rate limits (single job)            │ │
│  │  ❌ Sub-second latency (not needed)              │ │
│  └──────────────────────────────────────────────────┘ │
└────────────┬───────────────────────────────────────────┘
             │
             ▼
┌────────────────────────────────────────────────────────┐
│  LLM ENSEMBLE (Parallel or Sequential)                 │
│  • GPT-4o     (high accuracy, $$$)                     │
│  • Llama-70B  (balanced, $$)                           │
│  • Gemini-2.5 (fast, $)                                │
│                                                         │
│  Smart Routing:                                        │
│  • Ambiguous matches → GPT-4o                          │
│  • Clear matches → Gemini-2.5                          │
│                                                         │
│  Already in your code:                                 │
│  vendor_model_id: str = "gpt-4o"                       │
└────────────┬───────────────────────────────────────────┘
             │
             ▼
┌────────────────────────────────────────────────────────┐
│  BAYESIAN ENSEMBLE (llm_multivote_ensemble.py)         │
│  • Weighted voting across 3 models                     │
│  • Prior: P(match) = 0.15-0.20                         │
│  • Output: has_match + confidence                      │
└────────────┬───────────────────────────────────────────┘
             │
             ▼
┌────────────────────────────────────────────────────────┐
│  RESULTS (Delta Table)                                 │
│  • catalog.schema.product_matches                      │
│  • Versioned with Delta history                        │
│  • Can rollback if issues                              │
└────────────────────────────────────────────────────────┘
```

### Part 3: Monitoring & Observability (Simplified)
```
┌────────────────────────────────────────────────────────┐
│  MLFLOW EXPERIMENT TRACKING                            │
│  (NOT real-time inference tables!)                     │
│                                                         │
│  Each batch run logs:                                  │
│  • Total items processed                               │
│  • # matches found                                     │
│  • Total cost (aggregated)                             │
│  • Time taken (minutes/hours)                          │
│  • Accuracy (if gold labels available)                 │
│                                                         │
│  Frequency: Per batch job, not per request             │
└────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────┐
│  DATABRICKS SQL DASHBOARD (Daily/Weekly View)          │
│  • Cost trend over time                                │
│  • Match rate by category                              │
│  • Model performance comparison                        │
│  • Failed jobs / retry counts                          │
│                                                         │
│  Update: Once per day, not real-time                   │
└────────────────────────────────────────────────────────┘
```

---

## 📋 Architecture Decision Comparison

| Feature | Customer-Facing (Your Images) | Product Matching (Your Code) | Recommendation |
|---------|-------------------------------|------------------------------|----------------|
| **Latency** | <2 sec critical | Minutes/hours OK | ✅ Don't optimize for latency |
| **Uptime** | 99.95% SLA | Best-effort | ✅ Use checkpointing, not HA |
| **Inference Tables** | Required (audit trail) | Optional | ❌ Use batch summary logs instead |
| **Traffic Splitting** | For A/B testing | Not needed | ❌ Use offline evaluation |
| **Rate Limiting** | Per user/endpoint | Per job only | ✅ Simple global limits |
| **Guardrails (PII)** | Critical (customer data) | Low risk (internal) | ⚠️ Light PII checking |
| **Guardrails (Prompt Injection)** | Critical (user input) | Not needed (controlled input) | ❌ Skip this |
| **Cost Tracking** | Per request | Per batch job | ✅ Aggregate, not per-request |
| **Fallback Logic** | Automatic (complex) | Manual retry | ✅ Simple retry + checkpoint |
| **Vector Search** | Real-time queries | Batch pre-processing | ✅ Databricks Vector Search |
| **Model Serving** | Serverless endpoints | Batch API calls | ✅ Direct API, not Model Serving |
| **Monitoring** | Real-time dashboards | Daily/weekly reports | ✅ Batch monitoring |

---

## 🎯 Key Architectural Differences

### 1. **Request Pattern**
```python
# ❌ Customer-Facing (What your images show):
User → Gateway → LLM → Response (1000s per minute, unpredictable)

# ✅ Product Matching (What your code does):
Scheduled Job → Batch Process → Results (10,000s per day, predictable)
```

### 2. **Error Handling**
```python
# ❌ Customer-Facing:
- Must return response within 2 seconds
- Automatic fallback to backup models
- No user-facing errors

# ✅ Product Matching (from your code):
checkpoint_every: int = 100  # Save progress
resume: bool = True          # Resume from checkpoint
# Can retry entire job if failure
```

### 3. **Cost Model**
```python
# ❌ Customer-Facing:
- Variable cost per user request
- Unpredictable spikes
- Need per-user quotas

# ✅ Product Matching (your reality):
# Fixed, predictable batch cost
monthly_cost = (
    items_per_day * days_per_month * 
    cost_per_item * num_models
)
# Example: 10,000 items/day * 30 days * $0.003 * 3 models = $2,700/mo
```

### 4. **Monitoring Focus**
```python
# ❌ Customer-Facing (Your images show):
- Real-time request rate
- p95/p99 latency
- Error rate per second
- User activity

# ✅ Product Matching (What you need):
- Batch completion time
- Total cost per run
- Match accuracy
- Items processed
```

---

## 🚀 Implementation Recommendations

### Phase 1: Minimal AI Gateway (Week 1-2)

**Don't build the complex gateway from your images!** Instead:

```python
# SIMPLE AI GATEWAY FOR BATCH PROCESSING

class SimpleBatchAIGateway:
    """
    Simplified AI Gateway for batch product matching
    No real-time features, focused on reliability & cost
    """
    
    def __init__(self):
        # 1. Secret management (CRITICAL)
        self.api_keys = {
            "openai": dbutils.secrets.get("ai-gateway", "openai-key"),
            "together": dbutils.secrets.get("ai-gateway", "together-key"),
            "google": dbutils.secrets.get("ai-gateway", "google-key"),
        }
        
        # 2. Cost tracking (aggregated)
        self.batch_cost = 0.0
        self.batch_start_time = time.time()
        
        # 3. Simple retry logic
        self.max_retries = 3
        self.backoff_seconds = [1, 5, 15]
    
    def call_llm(self, vendor, model, messages, **kwargs):
        """
        Simple LLM call with retry, no complex routing
        """
        for attempt in range(self.max_retries):
            try:
                response = requests.post(
                    url=self.get_endpoint_url(vendor),
                    headers={"Authorization": f"Bearer {self.api_keys[vendor]}"},
                    json={"model": model, "messages": messages, **kwargs},
                    timeout=60  # 60 sec timeout is fine for batch!
                )
                
                # Track cost (simple aggregation)
                self.batch_cost += self.calculate_cost(response)
                
                return response.json()
            
            except Exception as e:
                if attempt < self.max_retries - 1:
                    time.sleep(self.backoff_seconds[attempt])
                else:
                    raise e
    
    def get_batch_summary(self):
        """
        Return summary for MLflow logging
        """
        return {
            "total_cost_usd": self.batch_cost,
            "batch_duration_sec": time.time() - self.batch_start_time,
            "avg_cost_per_item": self.batch_cost / self.items_processed if self.items_processed > 0 else 0
        }
```

### Phase 2: Databricks Integration (Week 3-4)

```python
# INTEGRATE WITH DATABRICKS FEATURES

class DatabricksProductMatchingPipeline:
    """
    Full pipeline using Databricks native features
    """
    
    def __init__(self):
        self.gateway = SimpleBatchAIGateway()
        self.vsc = VectorSearchClient()  # Databricks Vector Search
        
    def run_matching_batch(self, source_table: str, category: str):
        """
        Run matching for a batch of items
        """
        # Start MLflow run (not per-request logging!)
        with mlflow.start_run(run_name=f"match-{category}-{datetime.now()}"):
            
            # 1. Load data from Delta
            df = spark.table(source_table).filter(F.col("category") == category)
            
            # 2. Vector search (Databricks, not FAISS)
            candidates = self.retrieve_candidates_vector_search(df)
            
            # 3. LLM matching (your existing code)
            matches = self.gateway.run_llm_ensemble(candidates)
            
            # 4. Save results to Delta
            matches.write.format("delta").mode("append").saveAsTable("matches")
            
            # 5. Log to MLflow (batch summary only)
            summary = self.gateway.get_batch_summary()
            mlflow.log_metrics(summary)
            mlflow.log_param("category", category)
            mlflow.log_param("source_table", source_table)
            
        return matches
```

### Phase 3: Monitoring Dashboard (Week 5-6)

```sql
-- DATABRICKS SQL DASHBOARD (Not real-time!)
-- Update: Daily batch, not per-request

-- Widget 1: Cost Trend (Daily)
SELECT 
    DATE(batch_date) as date,
    SUM(total_cost_usd) as daily_cost,
    COUNT(*) as num_batches
FROM mlflow_experiments.batch_runs
WHERE batch_date >= CURRENT_DATE - INTERVAL 30 DAYS
GROUP BY DATE(batch_date)
ORDER BY date DESC;

-- Widget 2: Match Rate by Category
SELECT 
    category,
    COUNT(*) as total_items,
    SUM(CASE WHEN has_match THEN 1 ELSE 0 END) as matched,
    ROUND(100.0 * SUM(CASE WHEN has_match THEN 1 ELSE 0 END) / COUNT(*), 2) as match_rate_pct
FROM catalog.schema.product_matches
WHERE created_date >= CURRENT_DATE - INTERVAL 7 DAYS
GROUP BY category;

-- Widget 3: Model Performance
SELECT 
    model_name,
    AVG(accuracy) as avg_accuracy,
    AVG(cost_per_item_usd) as avg_cost,
    COUNT(*) as num_batches
FROM mlflow_experiments.model_metrics
WHERE run_date >= CURRENT_DATE - INTERVAL 30 DAYS
GROUP BY model_name;
```

---

## ⚠️ What NOT to Build

### ❌ Don't Build: Real-Time Inference Tables
```python
# Your images show this checkbox:
# ☐ Enable inference tables
# "Inference tables log all requests and responses into Delta tables"

# ❌ DON'T USE THIS FOR BATCH PROCESSING!
# Reason:
# - Creates a row per LLM call (10,000s of rows per batch)
# - High storage cost
# - Slow query performance
# - Designed for real-time debugging, not batch analytics

# ✅ INSTEAD: Use MLflow batch summaries
mlflow.log_metrics({
    "total_items": 10000,
    "matched": 1850,
    "total_cost": 27.50,
    "batch_time_min": 45
})
```

### ❌ Don't Build: Traffic Splitting
```python
# Your images show:
# 50% traffic → Model A
# 50% traffic → Model B

# ❌ DON'T USE THIS!
# Reason:
# - Designed for online A/B testing with users
# - Your use case: offline evaluation with gold labels
# - Adds complexity without benefit

# ✅ INSTEAD: Run separate batches for comparison
run_1 = run_matching(model="gpt4o")
run_2 = run_matching(model="llama70b")
compare_results(run_1, run_2, gold_labels)
```

### ❌ Don't Build: Complex Guardrails
```python
# Your images show:
# - Input guardrails (PII detection, prompt injection)
# - Output guardrails (content filtering)

# ❌ DON'T OVER-ENGINEER!
# Reason:
# - Input: Controlled product names (no user input)
# - Output: Product matches (no harmful content)
# - No customer-facing risk

# ✅ INSTEAD: Basic validation only
def validate_product_name(name: str) -> bool:
    # Simple checks only
    if len(name) > 500:  # Suspiciously long
        return False
    if name.strip() == "":  # Empty
        return False
    return True
```

---

## 💡 Key Insights from Code Analysis

### Your Current Architecture (from code)

```python
# STRENGTHS:
✅ Checkpointing/resume (critical for batch!)
✅ Multi-model ensemble (Bayesian voting)
✅ FAISS retrieval + cross-encoder reranking
✅ Cost tracking per request
✅ Batch processing with pandas

# GAPS:
⚠️ Hardcoded API keys (security risk)
⚠️ FAISS in-memory (scalability limit)
⚠️ No MLflow integration (can't compare runs)
⚠️ Direct API calls (no retry abstraction)
⚠️ CSV checkpoints (should use Delta)
```

### What to Keep vs Change

| Component | Current | Recommendation | Priority |
|-----------|---------|----------------|----------|
| **Checkpointing** | CSV files | ✅ Keep, but migrate to Delta | HIGH |
| **Multi-model** | 3 LLMs in parallel | ✅ Keep, add smart routing | MEDIUM |
| **Retrieval** | FAISS in-memory | 🔄 Migrate to Vector Search | **CRITICAL** |
| **API calls** | Direct requests | 🔄 Add retry wrapper | HIGH |
| **Cost tracking** | Per-request | ✅ Keep, aggregate better | MEDIUM |
| **Secrets** | Hardcoded | 🔄 Move to Databricks Secrets | **CRITICAL** |
| **Monitoring** | None | ➕ Add MLflow | HIGH |

---

## 📊 Cost-Benefit Analysis

### Option 1: Full AI Gateway (From Your Images)
```
Implementation Time: 8-10 weeks
Complexity: High
Features: Real-time logging, traffic splitting, complex guardrails
Cost: High (inference tables storage, real-time monitoring)

VERDICT: ❌ OVERKILL for batch product matching
```

### Option 2: Simplified Batch Gateway (Recommended)
```
Implementation Time: 3-4 weeks
Complexity: Low-Medium
Features: Secret management, retry logic, batch monitoring
Cost: Low (batch logs only, no real-time overhead)

VERDICT: ✅ PERFECT for your use case
```

### Option 3: Keep Current + Minimal Changes
```
Implementation Time: 1-2 weeks
Complexity: Low
Features: Just fix security (secrets) + add Vector Search
Cost: Minimal

VERDICT: ✅ Good starting point, can enhance later
```

---

## 🎯 Final Recommendations

### Priority 1: Security & Scalability (Week 1-2)
1. ✅ Move API keys to Databricks Secrets
2. ✅ Migrate FAISS → Databricks Vector Search
3. ✅ Add simple retry wrapper around API calls

### Priority 2: Monitoring & Cost Control (Week 3-4)
4. ✅ Add MLflow batch tracking
5. ✅ Create daily cost dashboard
6. ✅ Implement spending alerts

### Priority 3: Optimization (Week 5-6)
7. ✅ Add smart model routing (simple → cheap)
8. ✅ Implement batch API calls (where supported)
9. ✅ Optimize prompts for cost

### ❌ DON'T BUILD (Unnecessary for Batch)
- Real-time inference tables
- Traffic splitting / A/B testing infrastructure
- Complex PII guardrails
- Sub-second latency optimization
- Per-user rate limiting
- Automatic model fallbacks

---

## 📝 Questions to Ask Client in Briefing

Based on this analysis, **CRITICAL questions to add**:

### 1. Batch vs Real-Time Requirements
**Q:** "Is this system ever going to be real-time / user-facing, or will it always be batch scheduled jobs?"
- If batch only → Use simplified architecture
- If future real-time → Plan for migration path

### 2. Latency Expectations
**Q:** "What's acceptable processing time for 10,000 items?"
- If hours OK → Don't need expensive optimizations
- If <10 minutes → Need different approach

### 3. Current vs Future Scope
**Q:** "Are there other LLM use cases planned beyond product matching?"
- If product matching only → Simplified gateway
- If multiple use cases → May need more features

### 4. Integration with Existing Systems
**Q:** "Do you already have Databricks AI Gateway deployed for other use cases?"
- If yes → Align with existing patterns
- If no → Start simple, expand later

---

## ✅ Summary

**Your code analysis shows:**
- Batch processing pipeline (not real-time)
- Internal analytics workload (not customer-facing)
- Checkpointing/resume already implemented
- Cost tracking already in place
- Multi-model ensemble with Bayesian voting

**Your images show:**
- Real-time customer-facing architecture
- Complex guardrails and monitoring
- Traffic splitting for A/B testing
- Sub-second latency optimization

**Conclusion:**
**USE A SIMPLIFIED ARCHITECTURE!** You don't need 80% of the features shown in those Databricks AI Gateway images. Focus on:
1. Security (Secrets)
2. Scalability (Vector Search)
3. Monitoring (MLflow batch logs)
4. Cost control (Budget alerts)

Everything else is unnecessary overhead for a batch product matching use case.

---

**Document:** Architecture Analysis for Product Matching  
**Version:** 1.0  
**Date:** January 14, 2026  
**Recommendation:** Simplified Batch Architecture, NOT Real-Time Gateway
