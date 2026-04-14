# 🎯 Project Scope Alignment: AI Gateway for Product Matching Use Case

**Date:** January 14, 2026  
**Project:** AI Gateway Design & Setup (~4 weeks)  
**Specific Use Case:** Product Matching (Makro, Lotus's, Competitors)

---

## 📋 Actual Project Scope (From Client Document)

### Workstream: AI Gateway Design and Setup
**Timeline:** ~4 weeks

### Activities (From Scope Document):

1. ✅ **Gather requirements via workshops** for Enterprise AI Gateway, especially for the existing Product Matching used case

2. ✅ **Design AI Gateway Architecture** including the Databricks AI Gateway services map to the requirements & the workarounds for specific usage scenarios if any

3. ✅ **Conduct design read-out session** to obtain sign off on the AI gateway design

4. ✅ **Set up AI gateway in Dev environment** as per architecture design

5. ✅ **Set up foundational AI Guardrails** for FMAPI endpoints and External Model endpoints, such as:
   - Future PII Data masking
   - Basic Prompt filtering

6. ✅ **Set up foundational usage tracking, cost monitoring and payload logging**, such as:
   - Token usage
   - Latency
   - Cost per endpoint
   - User activity

7. ✅ **Set up foundational AI gateway dashboard** for monitoring

8. ✅ **Conduct Knowledge transfer** for the AI gateway design and set up

### Outcomes:
- AI Gateway requirement document
- AI Gateway design document
- Deployed Gateway in Dev environment
- Knowledge Transfer Document

---

## 🎯 Clarified Understanding

### What This Project IS:
✅ Set up **Databricks AI Gateway** infrastructure for Product Matching  
✅ Design architecture that fits **this specific use case**  
✅ Implement **guardrails appropriate for product matching** (not general chatbot)  
✅ Set up **monitoring for batch workloads** (not real-time)  
✅ **4-week timeline** (not 10+ weeks)  

### What This Project IS NOT:
❌ Building a general-purpose AI Gateway for all use cases  
❌ Implementing real-time customer-facing features  
❌ Full production deployment (Dev environment only)  
❌ Complex traffic splitting and A/B testing  

---

## 🏗️ Databricks AI Gateway Architecture - Adapted for Product Matching

### High-Level Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│  APPLICATION LAYER (Product Matching Pipeline)                   │
│  • Databricks Notebooks (your existing code)                     │
│  • Scheduled Jobs (daily/weekly matching runs)                   │
└────────────────────────┬─────────────────────────────────────────┘
                         │
                         ▼
┌──────────────────────────────────────────────────────────────────┐
│  DATABRICKS AI GATEWAY (Simplified for Batch)                    │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │  LAYER 1: Routing & Access Control                        │ │
│  │  • Route: "product-matching-gpt4o"                         │ │
│  │  • Route: "product-matching-llama"                         │ │
│  │  • Route: "product-matching-gemini"                        │ │
│  │  • Authentication: Service Principal / Personal Access Token│ │
│  └────────────────────────────────────────────────────────────┘ │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │  LAYER 2: Guardrails (Simplified for Product Names)       │ │
│  │  • Input validation (length, format)                       │ │
│  │  • Optional: Basic PII detection (if needed in future)     │ │
│  │  • Rate limiting: Per job (not per user)                   │ │
│  │  • No prompt injection detection (controlled input)        │ │
│  └────────────────────────────────────────────────────────────┘ │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │  LAYER 3: Monitoring & Logging (Batch-Optimized)          │ │
│  │  • Token usage tracking (aggregated per job)               │ │
│  │  • Cost per endpoint (daily/weekly summary)                │ │
│  │  • Latency tracking (average per batch)                    │ │
│  │  • Payload logging: OPTIONAL (batch summary vs all calls)  │ │
│  └────────────────────────────────────────────────────────────┘ │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │  LAYER 4: Credential Management                            │ │
│  │  • Databricks Secrets for API keys                         │ │
│  │  • Scope: "product-matching-secrets"                       │ │
│  │  • Keys: fmapi-key, openai-key, together-key, google-key  │ │
│  └────────────────────────────────────────────────────────────┘ │
└────────────────────────┬─────────────────────────────────────────┘
                         │
                         ▼
┌──────────────────────────────────────────────────────────────────┐
│  MODEL ENDPOINTS (FMAPI & External)                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐      │
│  │  FMAPI       │  │  OpenAI      │  │  Together AI     │      │
│  │  Gateway     │  │  (GPT-4o)    │  │  (Llama-3.3-70B) │      │
│  │  (Current)   │  │              │  │                  │      │
│  └──────────────┘  └──────────────┘  └──────────────────┘      │
│  ┌──────────────┐  ┌──────────────┐                            │
│  │  Google      │  │  Future OSS  │                            │
│  │  (Gemini)    │  │  (Typhoon)   │                            │
│  └──────────────┘  └──────────────┘                            │
└──────────────────────────────────────────────────────────────────┘
```

---

## 📊 Detailed Design Decisions for Product Matching

### 1. AI Gateway Routes Configuration

#### Route 1: GPT-4o for Complex Matching
```yaml
name: "product-matching-gpt4o"
route_type: "llm/v1/chat"
model:
  provider: "openai"
  name: "gpt-4o"
  config:
    temperature: 0.0
    max_tokens: 300
    
guardrails:
  input:
    - type: "length_check"
      max_length: 2000  # Reasonable for product lists
  
  rate_limits:
    - type: "endpoint_level"
      requests_per_minute: 100  # Batch workload
      
monitoring:
  usage_tracking: true
  payload_logging: false  # Too verbose for batch
  cost_tracking: true
```

#### Route 2: Llama-3.3-70B for Balanced Performance
```yaml
name: "product-matching-llama"
route_type: "llm/v1/chat"
model:
  provider: "together"
  name: "meta-llama/Llama-3.3-70B-Instruct-Turbo"
  config:
    temperature: 0.0
    max_tokens: 300
    
guardrails:
  input:
    - type: "length_check"
      max_length: 2000
  
  rate_limits:
    - type: "endpoint_level"
      requests_per_minute: 100
      
monitoring:
  usage_tracking: true
  payload_logging: false
  cost_tracking: true
```

#### Route 3: Gemini-2.5 for Fast Processing
```yaml
name: "product-matching-gemini"
route_type: "llm/v1/chat"
model:
  provider: "google"
  name: "gemini-2.5-flash"
  config:
    temperature: 0.0
    max_tokens: 300
    
guardrails:
  input:
    - type: "length_check"
      max_length: 2000
  
  rate_limits:
    - type: "endpoint_level"
      requests_per_minute: 150  # Faster model
      
monitoring:
  usage_tracking: true
  payload_logging: false
  cost_tracking: true
```

---

## 🛡️ Guardrails Design (Simplified for Product Matching)

### Input Guardrails

#### 1. Length Validation (Essential)
```python
def validate_input_length(prompt: str) -> bool:
    """
    Ensure prompt isn't suspiciously long
    Product matching prompts should be <2000 chars
    """
    if len(prompt) > 2000:
        raise ValueError(f"Input too long: {len(prompt)} chars (max: 2000)")
    return True
```

#### 2. Basic Format Validation (Essential)
```python
def validate_input_format(prompt: str) -> bool:
    """
    Ensure prompt has expected structure for product matching
    """
    if not prompt.strip():
        raise ValueError("Empty prompt")
    
    # Should contain product names
    if len(prompt.strip()) < 10:
        raise ValueError("Prompt too short for product matching")
    
    return True
```

#### 3. Optional: Future PII Detection (Thai-specific)
```python
def detect_pii_thai(text: str) -> tuple[str, bool]:
    """
    Optional: Detect and mask PII if product data contains it
    Currently LOW PRIORITY for product names
    """
    pii_found = False
    masked_text = text
    
    # Thai phone: 08x-xxx-xxxx
    if re.search(r'0[689]\d{8}', text):
        masked_text = re.sub(r'0[689]\d{8}', '[PHONE]', masked_text)
        pii_found = True
    
    # Thai ID: 13 digits
    if re.search(r'\b\d{13}\b', text):
        masked_text = re.sub(r'\b\d{13}\b', '[ID]', masked_text)
        pii_found = True
    
    return masked_text, pii_found

# NOTE: This is for FUTURE use if product descriptions 
# ever include customer data. Current product names are clean.
```

#### 4. NOT NEEDED: Prompt Injection Detection ❌
```python
# ❌ DON'T IMPLEMENT THIS for product matching
# Reason: Input is controlled (product names from database)
# No user-generated content that could contain injection attacks

# def detect_prompt_injection(text: str) -> bool:
#     # NOT NEEDED for this use case
#     pass
```

### Output Guardrails

#### 1. Format Validation (Essential)
```python
def validate_output_format(response: dict) -> bool:
    """
    Ensure LLM returns expected format for product matching
    """
    # Expected: {"match_index": int, "reasoning": str}
    # or: list of indices [1, 2, 5]
    
    if not isinstance(response, (dict, list)):
        raise ValueError("Invalid response format")
    
    if isinstance(response, dict):
        if "match_index" not in response:
            raise ValueError("Missing match_index in response")
    
    return True
```

#### 2. NOT NEEDED: Content Filtering ❌
```python
# ❌ DON'T IMPLEMENT content filtering for product matching
# Reason: Output is structured (indices + reasoning)
# No harmful content possible in product matching responses
```

---

## 📊 Monitoring & Dashboard Design

### 1. Usage Tracking (Batch-Optimized)

#### What to Track (Essential):
```python
# Per batch job (NOT per request):
{
    "job_id": "match_freshfood_2026-01-14",
    "start_time": "2026-01-14 08:00:00",
    "end_time": "2026-01-14 09:15:00",
    "duration_minutes": 75,
    
    # Aggregated metrics:
    "total_items": 10000,
    "total_requests": 30000,  # 3 models * 10k items
    
    # Token usage (aggregated):
    "total_prompt_tokens": 15000000,
    "total_completion_tokens": 3000000,
    "total_tokens": 18000000,
    
    # Cost (aggregated):
    "gpt4o_cost": 45.50,
    "llama_cost": 15.80,
    "gemini_cost": 5.40,
    "total_cost": 66.70,
    
    # Performance:
    "avg_latency_ms": 1250,
    "error_count": 5,
    "retry_count": 12,
    
    # Results:
    "matches_found": 1850,
    "no_matches": 8150,
    "match_rate": 0.185
}
```

#### What NOT to Track ❌:
```python
# ❌ Don't log every single LLM call
# Reason: 30,000 rows per batch = excessive storage
# Your code already checkpoints to CSV (sufficient)

# ❌ Don't track per-user metrics
# Reason: Single scheduled job, not multi-user

# ❌ Don't track real-time request rate
# Reason: Batch job, not real-time service
```

### 2. Databricks SQL Dashboard (Daily/Weekly View)

#### Panel 1: Cost Tracking
```sql
-- Daily cost trend
SELECT 
    DATE(start_time) as date,
    SUM(total_cost) as daily_cost,
    SUM(total_items) as items_processed,
    ROUND(SUM(total_cost) / SUM(total_items), 4) as cost_per_item
FROM ai_gateway.product_matching_jobs
WHERE start_time >= CURRENT_DATE - INTERVAL 30 DAYS
GROUP BY DATE(start_time)
ORDER BY date DESC;

-- Cost by model
SELECT 
    'GPT-4o' as model,
    SUM(gpt4o_cost) as total_cost,
    ROUND(AVG(gpt4o_cost / total_items), 4) as avg_cost_per_item
FROM ai_gateway.product_matching_jobs
WHERE start_time >= CURRENT_DATE - INTERVAL 7 DAYS
UNION ALL
SELECT 'Llama-70B', SUM(llama_cost), ROUND(AVG(llama_cost / total_items), 4)
FROM ai_gateway.product_matching_jobs
WHERE start_time >= CURRENT_DATE - INTERVAL 7 DAYS
UNION ALL
SELECT 'Gemini-2.5', SUM(gemini_cost), ROUND(AVG(gemini_cost / total_items), 4)
FROM ai_gateway.product_matching_jobs
WHERE start_time >= CURRENT_DATE - INTERVAL 7 DAYS;
```

#### Panel 2: Performance Metrics
```sql
-- Batch completion times
SELECT 
    job_id,
    start_time,
    duration_minutes,
    total_items,
    ROUND(total_items / duration_minutes, 0) as items_per_minute,
    error_count,
    match_rate
FROM ai_gateway.product_matching_jobs
WHERE start_time >= CURRENT_DATE - INTERVAL 7 DAYS
ORDER BY start_time DESC;
```

#### Panel 3: Match Quality
```sql
-- Match rate by category (if available)
SELECT 
    category,
    COUNT(*) as total_items,
    SUM(CASE WHEN has_match THEN 1 ELSE 0 END) as matched,
    ROUND(100.0 * SUM(CASE WHEN has_match THEN 1 ELSE 0 END) / COUNT(*), 2) as match_rate_pct
FROM catalog.schema.product_matches
WHERE created_date >= CURRENT_DATE - INTERVAL 7 DAYS
GROUP BY category
ORDER BY match_rate_pct DESC;
```

#### Panel 4: Error Tracking
```sql
-- Errors and retries
SELECT 
    DATE(start_time) as date,
    SUM(error_count) as total_errors,
    SUM(retry_count) as total_retries,
    ROUND(100.0 * SUM(error_count) / SUM(total_requests), 2) as error_rate_pct
FROM ai_gateway.product_matching_jobs
WHERE start_time >= CURRENT_DATE - INTERVAL 30 DAYS
GROUP BY DATE(start_time)
ORDER BY date DESC;
```

---

## 🔐 Secret Management (Databricks Secrets)

### Setup in Dev Environment

```python
# Step 1: Create secret scope
databricks secrets create-scope product-matching-secrets

# Step 2: Add API keys
databricks secrets put-secret product-matching-secrets fmapi-key
databricks secrets put-secret product-matching-secrets openai-key
databricks secrets put-secret product-matching-secrets together-key
databricks secrets put-secret product-matching-secrets google-key

# Step 3: Grant access (Dev environment)
databricks secrets put-acl product-matching-secrets \
    --principal data-scientists \
    --permission READ

databricks secrets put-acl product-matching-secrets \
    --principal platform-admins \
    --permission MANAGE
```

### Usage in Code

```python
# In your notebooks (replace hardcoded keys):

# ❌ OLD (from your code):
GATEWAY_API_KEY = "llm_gw_PqzEcpC6qJohXAVxTtEFZQWOwRjI4qTy"

# ✅ NEW:
GATEWAY_API_KEY = dbutils.secrets.get(
    scope="product-matching-secrets", 
    key="fmapi-key"
)
```

---

## 📋 4-Week Implementation Plan

### Week 1: Requirements & Design
```
Day 1-2: Requirements Workshop
- Review existing product matching code
- Document current FMAPI usage
- Identify guardrail requirements (minimal for this use case)
- Define monitoring needs (batch-appropriate)

Day 3-4: Architecture Design
- Design AI Gateway routes (3 models)
- Design guardrails (simplified for product names)
- Design monitoring schema (batch summaries)
- Document workarounds if any

Day 5: Design Read-out
- Present architecture to stakeholders
- Obtain sign-off
- Address questions/concerns
```

### Week 2: Dev Environment Setup
```
Day 1-2: AI Gateway Configuration
- Set up Databricks AI Gateway in Dev workspace
- Configure 3 routes (GPT-4o, Llama, Gemini)
- Test basic connectivity

Day 3: Secrets Management
- Create secret scope
- Migrate API keys from hardcoded to secrets
- Test secret access

Day 4-5: Guardrails Implementation
- Implement input length validation
- Implement format validation
- Optional: Basic PII detection (low priority)
- Test guardrails with sample data
```

### Week 3: Monitoring & Integration
```
Day 1-2: Monitoring Setup
- Create Delta table for job logs
- Implement batch summary logging
- Test with sample batch

Day 3-4: Dashboard Creation
- Build Databricks SQL dashboard
- 4 panels: Cost, Performance, Quality, Errors
- Set up refresh schedule (daily)

Day 5: Code Integration
- Update existing notebooks to use AI Gateway
- Replace direct API calls with gateway routes
- Test end-to-end with small batch
```

### Week 4: Testing & Knowledge Transfer
```
Day 1-2: Integration Testing
- Run full batch in Dev (10k items)
- Validate cost tracking
- Validate monitoring data
- Fix any issues

Day 3: Documentation
- AI Gateway requirement document
- AI Gateway design document
- Knowledge Transfer document
- Operational runbook

Day 4-5: Knowledge Transfer Sessions
- Session 1: Architecture overview
- Session 2: How to use AI Gateway
- Session 3: Monitoring & troubleshooting
- Session 4: Q&A and hands-on
```

---

## 📄 Deliverables (From Scope)

### 1. AI Gateway Requirement Document
**Content:**
- Product matching use case description
- Current architecture analysis (your code)
- Requirements for AI Gateway
  - Route requirements (3 models)
  - Guardrail requirements (simplified)
  - Monitoring requirements (batch-optimized)
- Constraints and assumptions
- Success criteria

### 2. AI Gateway Design Document
**Content:**
- High-level architecture diagram
- Detailed route configurations
- Guardrail specifications
- Monitoring schema design
- Secret management approach
- Integration with existing code
- Deployment plan (Dev)

### 3. Deployed Gateway in Dev Environment
**Components:**
- 3 configured routes (GPT-4o, Llama, Gemini)
- Secret scope with API keys
- Guardrails implemented
- Monitoring tables created
- Dashboard deployed
- Sample integration in notebook

### 4. Knowledge Transfer Document
**Content:**
- How to use AI Gateway for product matching
- How to add new routes if needed
- How to monitor costs and performance
- How to troubleshoot common issues
- FAQ section
- Contact information for support

---

## 🎯 Key Differences from Standard AI Gateway

| Standard AI Gateway | Product Matching Gateway |
|---------------------|--------------------------|
| Real-time inference tables | ❌ Batch summary logs |
| Traffic splitting | ❌ Not needed (offline eval) |
| Per-user rate limits | ❌ Per-job limits |
| Complex PII guardrails | ⚠️ Optional (low priority) |
| Prompt injection detection | ❌ Not needed (controlled input) |
| Sub-second latency | ❌ Not optimized (batch OK) |
| Payload logging (all calls) | ❌ Summary only |
| 24/7 monitoring | ✅ Daily/weekly dashboards |
| High availability | ⚠️ Best-effort (can retry) |

---

## ✅ Acceptance Criteria

### Functional Requirements:
- ✅ AI Gateway routes accessible from Databricks notebooks
- ✅ API keys stored in Databricks Secrets (no hardcoded)
- ✅ Basic guardrails prevent invalid inputs
- ✅ Cost tracked per batch job
- ✅ Dashboard shows daily cost trends
- ✅ Integration tested with 1,000+ items

### Non-Functional Requirements:
- ✅ Documentation complete (4 documents)
- ✅ Knowledge transfer sessions conducted
- ✅ Dev environment stable and accessible
- ✅ Monitoring refreshes daily (not real-time)
- ✅ Can process 10,000 items in <2 hours

---

## 💡 Recommendations for Workshop

### Questions to Ask:

1. **Current State:**
   - "What's your monthly FMAPI spend currently?"
   - "How often do you run product matching? (daily/weekly)"
   - "How many items per batch typically?"

2. **Guardrails:**
   - "Do product descriptions ever contain customer PII?"
   - "What's acceptable failure rate? (1%, 5%?)"
   - "Should we block processing if guardrails trigger?"

3. **Monitoring:**
   - "Who needs access to cost dashboard?"
   - "What cost threshold should trigger alerts?"
   - "Daily monitoring sufficient, or need more frequent?"

4. **Future:**
   - "Plans to add more categories beyond fresh food?"
   - "Other LLM use cases planned (not product matching)?"
   - "Timeline for production deployment?"

---

## 🚀 Quick Wins (Can Implement Immediately)

### Week 0 (Before Official Start):
```python
# 1. Move to secrets (1 hour)
# Replace in 2-llm-matching.py:
GATEWAY_API_KEY = dbutils.secrets.get("product-matching-secrets", "fmapi-key")

# 2. Add simple logging (2 hours)
import mlflow
mlflow.log_metrics({
    "total_cost": total_cost,
    "items_processed": len(df),
    "duration_sec": time.time() - start_time
})

# 3. Add input validation (1 hour)
def validate_input(prompt: str):
    if len(prompt) > 2000:
        raise ValueError("Input too long")
    if not prompt.strip():
        raise ValueError("Empty input")
```

---

**Document:** Project Scope Alignment  
**Version:** 1.0  
**Date:** January 14, 2026  
**Timeline:** 4 weeks  
**Focus:** Databricks AI Gateway for Product Matching Use Case Only
