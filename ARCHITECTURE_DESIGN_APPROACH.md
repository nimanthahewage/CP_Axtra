# 🏗️ Architecture Design Approach - AI Gateway for Product Matching

**Date:** January 14, 2026  
**Project:** AI Gateway Design & Setup (4 weeks)  
**Use Case:** Product Matching (Batch Processing)

---

## 📋 Table of Contents

1. [Architecture Design Process](#architecture-design-process)
2. [Step 1: Understand Current State](#step-1-understand-current-state)
3. [Step 2: Define Requirements](#step-2-define-requirements)
4. [Step 3: Design Components](#step-3-design-components)
5. [Step 4: Document Architecture](#step-4-document-architecture)
6. [Step 5: Validate & Get Sign-off](#step-5-validate--get-sign-off)
7. [Architecture Artifacts](#architecture-artifacts)
8. [Design Review Checklist](#design-review-checklist)

---

## 🎯 Architecture Design Process

### Overview: 5-Step Approach

```
Step 1: Understand Current State (2 days)
    ↓
Step 2: Define Requirements (1 day - workshop)
    ↓
Step 3: Design Components (2-3 days)
    ↓
Step 4: Document Architecture (2 days)
    ↓
Step 5: Validate & Get Sign-off (1 day)
    ↓
Total: 5-7 days (Week 1 of project)
```

---

## 📊 STEP 1: Understand Current State

### 1.1 Map Existing Architecture

#### A. Document Current Data Flow

Create a visual diagram of how your product matching currently works:

```
┌─────────────────────────────────────────────────────────────────┐
│ 👤 DATA SCIENTIST (Manual Execution)                            │
│                                                                  │
│ Opens Databricks Notebook:                                      │
│   • 0-clean-and-embed.py                                        │
│   • 1-retrieve-candidates.py                                    │
│   • 2-llm-matching.py                                           │
│   • 3-llm-remark.py                                             │
│                                                                  │
│ Clicks "Run All" or runs cells one-by-one                       │
│ Monitors progress in notebook                                   │
│ Reviews results manually                                        │
└─────────────────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────────────┐
│ NOTEBOOK 1: 0-clean-and-embed.py (Manual Run)                  │
│                                                                  │
│ Source Tables (Delta)                                           │
│   ├── master_product_catalog                                    │
│   └── competitor_products                                       │
│         ↓                                                        │
│ Clean & Preprocess (clean_utils.py)                            │
│   ├── Remove Thai sale words (ลดราคา, โปรโมชั่น)               │
│   ├── Standardize units (กก→KG, กรัม→G)                         │
│   ├── Remove codes (#120, ST2024)                               │
│   └── Normalize whitespace                                      │
│         ↓                                                        │
│ Generate Embeddings (embedding_utils.py)                        │
│   ├── Model: intfloat/multilingual-e5-small                     │
│   ├── Dimension: 384                                             │
│   └── Output: list[float] per product                           │
│         ↓                                                        │
│ 👤 User sees progress bar (tqdm)                                │
│ 👤 User waits for completion (~5-10 mins)                       │
└─────────────────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────────────┐
│ NOTEBOOK 2: 1-retrieve-candidates.py (Manual Run)              │
│                                                                  │
│ FAISS Index Creation (retrieve_rerank.py)                      │
│   ├── IndexFlatIP (inner product similarity)                    │
│   ├── In-memory index (~10K-100K items)                         │
│   └── ⚠️  LIMITATION: Max ~1M vectors                           │
│         ↓                                                        │
│ Retrieve Top-K Candidates                                       │
│   ├── k=15-20 candidates per query                              │
│   ├── Cosine similarity search                                  │
│   └── Checkpoint to CSV every batch                             │
│         ↓                                                        │
│ Cross-Encoder Reranking                                         │
│   ├── Model: BAAI/bge-reranker-v2-m3                           │
│   ├── Rerank to top-5 candidates                                │
│   └── Score: 0.0-1.0 (higher = better match)                   │
│         ↓                                                        │
│ 👤 User sees progress bar                                       │
│ 👤 User reviews candidate table output                          │
│ 👤 User decides whether to proceed                              │
└─────────────────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────────────┐
│ NOTEBOOK 3: 2-llm-matching.py (Manual Run - EXPENSIVE!)        │
│                                                                  │
│ ⚠️  CURRENT ISSUES - TO BE FIXED BY AI GATEWAY:                │
│                                                                  │
│ API Calls (Direct HTTP requests)                                │
│   ├── ❌ Hardcoded API key (line 29)                           │
│   ├── ❌ No retry logic with exponential backoff               │
│   ├── ❌ No rate limiting                                      │
│   ├── ❌ No request/response validation                        │
│   ├── ❌ Manual cost tracking only                             │
│   └── ❌ If notebook crashes, lose progress                    │
│         ↓                                                        │
│ Model 1: GPT-4o (OpenAI)                                        │
│   ├── Via: FMAPI Gateway                                         │
│   ├── Temperature: 0.0                                           │
│   ├── Max tokens: 300                                            │
│   └── Cost: ~$0.015 per item                                    │
│         ↓                                                        │
│ Model 2: Llama-3.3-70B (Together AI)                           │
│   ├── Via: FMAPI Gateway                                         │
│   ├── Temperature: 0.0                                           │
│   ├── Max tokens: 300                                            │
│   └── Cost: ~$0.005 per item                                    │
│         ↓                                                        │
│ Model 3: Gemini-2.5-flash (Google)                             │
│   ├── Via: FMAPI Gateway                                         │
│   ├── Temperature: 0.0                                           │
│   ├── Max tokens: 300                                            │
│   └── Cost: ~$0.002 per item                                    │
│         ↓                                                        │
│ Checkpoint Every 100 Items                                      │
│   ├── Save to CSV: checkpoint_{timestamp}.csv                   │
│   ├── Resume capability: resume=True                             │
│   └── ✅ This works well - preserve it                         │
│         ↓                                                        │
│ 👤 User watches progress bar for 30-60+ mins                    │
│ 👤 User manually checks CSV checkpoints if crash                │
│ 👤 User prints cost at end: "Total spent: $127.50"             │
│ 💰 NO AUTOMATIC COST ALERTS if spending too much                │
└─────────────────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────────────┐
│ NOTEBOOK 4: 3-llm-remark.py (Optional Manual Run)              │
│                                                                  │
│ Bayesian Ensemble Logic (llm_multivote_ensemble.py)            │
│   ├── Prior: P(match) = 0.15-0.20                              │
│   ├── Model sensitivity/specificity per model                   │
│   ├── Weighted voting by accuracy                               │
│   └── Output: Final match decision + confidence                 │
│         ↓                                                        │
│ ✅ 78-80% accuracy on fresh food category                       │
│ 👤 User reviews results in DataFrame display                    │
│ 👤 User manually exports to CSV or Delta                        │
└─────────────────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────────────┐
│ 👤 MANUAL OUTPUT REVIEW                                         │
│                                                                  │
│ • Data scientist reviews matched pairs                          │
│ • Spot checks accuracy                                          │
│ • Manually saves results to final table                         │
│ • Shares results via email/Slack                                │
│ • NO AUTOMATIC REPORTING                                        │
└─────────────────────────────────────────────────────────────────┘

⚠️  CURRENT WORKFLOW CHARACTERISTICS:
═══════════════════════════════════════════════════════════════

1. 👤 FULLY MANUAL: Data scientist runs each notebook manually
2. ⏱️  TIME INTENSIVE: Must monitor notebooks (1-2 hours total)
3. 🔄 SEQUENTIAL: Must run notebooks in order (0→1→2→3)
4. 💰 NO COST VISIBILITY: Only see costs after notebook finishes
5. ❌ CRASH RISK: If notebook crashes, must resume manually
6. 📊 MANUAL ANALYSIS: No automatic dashboards or reporting
7. 🔑 SECURITY RISK: API key visible in notebook source code
8. 🚫 NO GUARDRAILS: Can accidentally run expensive queries
```

#### B. Document Current Pain Points

Create a table mapping problems to AI Gateway solutions:

| Current Issue | Impact | AI Gateway Solution | Automation Opportunity |
|--------------|--------|---------------------|------------------------|
| 👤 Fully manual execution | 🔴 CRITICAL: Data scientist's time wasted (1-2hrs per run) | AI Gateway + Workflows | **Schedule notebooks as jobs** |
| Hardcoded API keys (line 29 in code) | 🔴 CRITICAL: Security risk, hard to rotate | Databricks Secrets integration | Auto-rotate with Jobs |
| No cost visibility during run | 🔴 CRITICAL: Can't stop if spending too much | Real-time cost tracking + alerts | Alert before hitting budget |
| Must monitor progress | 🟠 HIGH: Can't context-switch during run | Background job execution | Email/Slack notification when done |
| No retry logic | 🟡 MEDIUM: Manual rerun on failures | Built-in retry with exponential backoff | Auto-retry, no manual intervention |
| Notebook crash = lost work | 🟠 HIGH: Even with checkpoints, must resume manually | Workflow orchestration | Auto-resume from checkpoint |
| No rate limiting | 🟡 MEDIUM: Risk of hitting provider limits | Configurable rate limits per endpoint | Never hit limits |
| Manual cost tracking | � HIGH: Hard to optimize spending | Automatic cost tracking & alerting | Daily/weekly cost reports |
| No input validation | 🟢 LOW: Controlled input (product names) | Optional guardrails (length, format) | Prevent accidental bad inputs |
| No centralized monitoring | 🟡 MEDIUM: Hard to debug issues | Dashboard with cost, latency, errors | See all runs in one place |
| FAISS scalability | 🟠 HIGH: Won't scale beyond ~1M vectors | Migrate to Databricks Vector Search | Handle growth automatically |
| Sequential execution | 🟡 MEDIUM: Must run notebooks in order | Workflow DAG (0→1→2→3) | Auto-run full pipeline |
| No historical tracking | 🟡 MEDIUM: Can't compare runs over time | Delta logs + dashboard | Trend analysis |

### CRITICAL INSIGHT: You Need More Than Just AI Gateway! 🚨

**Your current workflow has TWO problems:**

1. ❌ **LLM API calls are not managed** (API Gateway solves this)
2. ❌ **Entire process is manual** (Databricks Workflows solves this)

**Recommended Solution: AI Gateway + Workflows**

```
┌──────────────────────────────────────────────────────────────┐
│ DATABRICKS WORKFLOWS (Scheduler + Orchestrator)              │
│                                                               │
│ Scheduled Job: "Product Matching - Fresh Food"               │
│ Trigger: Weekly on Monday 8am                                │
│ Notebooks in sequence:                                       │
│   1. 0-clean-and-embed.py                                    │
│   2. 1-retrieve-candidates.py                                │
│   3. 2-llm-matching.py  ←── Uses AI Gateway                 │
│   4. 3-llm-remark.py                                         │
│                                                               │
│ On completion:                                                │
│   • Send Slack notification                                   │
│   • Email summary report                                      │
│   • If failed: Auto-retry 2x, then alert                     │
└──────────────────────────────────────────────────────────────┘
                         ↓
┌──────────────────────────────────────────────────────────────┐
│ DATABRICKS AI GATEWAY (For Step 3: LLM Matching)            │
│                                                               │
│   • Secure API key management                                 │
│   • Automatic retry on failures                               │
│   • Rate limiting                                             │
│   • Cost tracking per run                                     │
│   • Cost alerts (if >$100, notify)                           │
└──────────────────────────────────────────────────────────────┘
```

**Time Savings:**
- Currently: 1-2 hours of manual monitoring per run
- With Workflows + AI Gateway: 0 hours (runs unattended)
- **ROI: 4-8 hours per week saved** (assuming 2-4 runs/week)

#### C. Gather Metrics (Last 3 Months)

Create a baseline metrics document:

```markdown
## Current Performance Baseline

### Cost Metrics:
- Monthly LLM spend: $_______ (gather from invoices)
- Cost per item: $_______
- Breakdown:
  - GPT-4o: _____% of cost
  - Llama-70B: _____% of cost
  - Gemini-2.5: _____% of cost

### Performance Metrics:
- Average batch size: _______ items
- Processing time: _______ hours per 10K items
- Items per minute: _______
- Error rate: _______%

### Quality Metrics:
- Match success rate: 78-80% (fresh food)
- False positive rate: _______%
- Manual review required: _______%
```

---

## 📝 STEP 2: Define Requirements

### 2.1 Conduct Requirements Workshop

**Use the WORKSHOP_REQUIREMENTS_GATHERING.md document** you already have.

**Key outputs:**
1. ✅ Prioritized feature list (must-have vs nice-to-have)
2. ✅ Guardrail requirements (simplified for product matching)
3. ✅ Monitoring requirements (batch-optimized)
4. ✅ Success criteria (measurable)

### 2.2 Create Requirements Traceability Matrix

Map workshop answers to architectural decisions:

| Requirement ID | Requirement | Priority | Architectural Decision | Component |
|---------------|-------------|----------|------------------------|-----------|
| REQ-001 | Secure API key storage | CRITICAL | Use Databricks Secrets | Secret Management |
| REQ-002 | 3 LLM endpoints | CRITICAL | Configure 3 AI Gateway routes | Gateway Routes |
| REQ-003 | Cost tracking | HIGH | Log to Delta table per batch | Monitoring |
| REQ-004 | Input length validation | MEDIUM | Guardrail: max 2000 chars | Guardrails |
| REQ-005 | Daily cost dashboard | HIGH | Databricks SQL dashboard | Monitoring |
| REQ-006 | Minimal code changes | HIGH | Drop-in replacement API | Integration |
| REQ-007 | Checkpoint preservation | MEDIUM | Keep CSV + add Delta option | Integration |
| REQ-008 | Error retry | MEDIUM | Built-in retry (3x, exp backoff) | Gateway Logic |

---

## 🏗️ STEP 3: Design Components

### 3.1 Design AI Gateway Routes

For each LLM endpoint, design the route configuration:

#### Template: Route Configuration

```yaml
# Route 1: GPT-4o for Product Matching
---
route_name: "product-matching-gpt4o"
route_type: "llm/v1/chat"

# Model Configuration
model:
  provider: "openai"
  name: "gpt-4o"
  config:
    temperature: 0.0      # Deterministic matching
    max_tokens: 300       # Sufficient for match + reasoning
    top_p: 1.0
    frequency_penalty: 0.0
    presence_penalty: 0.0

# Endpoint Configuration
endpoint:
  base_url: "https://api.cpaxtra.info/v1/standard/inference"
  authentication:
    type: "bearer_token"
    secret_scope: "product-matching-secrets"
    secret_key: "fmapi-key"

# Guardrails
guardrails:
  input:
    - type: "length_validation"
      max_length: 2000
      action: "reject"  # or "warn"
    
    - type: "format_validation"
      min_length: 10
      action: "reject"
    
    # Future: Add PII detection if needed
    # - type: "pii_detection"
    #   languages: ["th", "en"]
    #   action: "mask"
  
  output:
    - type: "json_validation"
      schema: 
        type: "object"
        required: ["match_index"]
      action: "retry"  # Retry if format wrong
    
    - type: "response_length"
      max_tokens: 500
      action: "warn"

# Rate Limiting
rate_limits:
  - type: "endpoint_level"
    requests_per_minute: 100
    requests_per_hour: 5000
    requests_per_day: 50000
  
  - type: "cost_limit"
    max_cost_per_day: 50.0  # USD
    action: "alert"  # or "block"

# Retry Configuration
retry:
  enabled: true
  max_attempts: 3
  backoff_strategy: "exponential"
  initial_delay_ms: 1000
  max_delay_ms: 10000
  retry_on:
    - "429"  # Rate limit
    - "500"  # Server error
    - "502"  # Bad gateway
    - "503"  # Service unavailable
    - "timeout"

# Timeout Configuration
timeouts:
  connect_timeout_ms: 5000
  read_timeout_ms: 60000  # 1 minute for batch

# Monitoring
monitoring:
  usage_tracking: true
  cost_tracking: true
  latency_tracking: true
  payload_logging: false  # Too verbose for batch
  error_logging: true
  
  # Aggregate at job level
  aggregation_level: "job"  # vs "request"
  
  # Log destination
  log_table: "catalog.schema.ai_gateway_batch_logs"

# Caching (Optional)
caching:
  enabled: false  # Enable if you reprocess same items
  ttl_hours: 168  # 1 week
  cache_key_fields: ["query_product_name", "candidate_names"]

# Tags (for filtering in dashboard)
tags:
  use_case: "product_matching"
  category: "fresh_food"
  environment: "dev"
  cost_center: "data_science"
```

**Repeat for Route 2 (Llama) and Route 3 (Gemini)** with appropriate configurations.

---

### 3.2 Design Guardrails Layer

#### Guardrail Decision Tree

```
Input Received
    ↓
┌───────────────────────────────────────┐
│ Guardrail 1: Length Validation       │
│                                       │
│ IF len(prompt) > 2000:               │
│    → REJECT with error                │
│ IF len(prompt) < 10:                 │
│    → REJECT with error                │
│ ELSE:                                 │
│    → PASS to next guardrail           │
└───────────────────────────────────────┘
    ↓
┌───────────────────────────────────────┐
│ Guardrail 2: Format Validation       │
│                                       │
│ IF not prompt.strip():               │
│    → REJECT with error                │
│ IF contains_null_bytes(prompt):      │
│    → REJECT with error                │
│ ELSE:                                 │
│    → PASS to next guardrail           │
└───────────────────────────────────────┘
    ↓
┌───────────────────────────────────────┐
│ Guardrail 3: PII Detection           │
│ (OPTIONAL - LOW PRIORITY)            │
│                                       │
│ IF detect_thai_phone(prompt):        │
│    → MASK and LOG warning             │
│ IF detect_thai_id(prompt):           │
│    → MASK and LOG warning             │
│ ELSE:                                 │
│    → PASS to LLM                      │
└───────────────────────────────────────┘
    ↓
┌───────────────────────────────────────┐
│ Route to LLM Endpoint                 │
└───────────────────────────────────────┘
    ↓
┌───────────────────────────────────────┐
│ LLM Response Received                 │
└───────────────────────────────────────┘
    ↓
┌───────────────────────────────────────┐
│ Guardrail 4: Output Format Validation│
│                                       │
│ IF not valid_json(response):         │
│    → RETRY (up to 3 times)            │
│ IF missing "match_index":            │
│    → RETRY with clearer prompt        │
│ ELSE:                                 │
│    → RETURN to application            │
└───────────────────────────────────────┘
```

#### Guardrail Implementation (Python)

```python
# File: guardrails/product_matching_guardrails.py

from typing import Dict, Tuple, Optional
import re
import json

class ProductMatchingGuardrails:
    """
    Simplified guardrails for product matching use case.
    Focused on validation, not security (controlled input).
    """
    
    def __init__(self, config: Dict):
        self.max_prompt_length = config.get("max_prompt_length", 2000)
        self.min_prompt_length = config.get("min_prompt_length", 10)
        self.enable_pii_detection = config.get("enable_pii_detection", False)
    
    def validate_input(self, prompt: str) -> Tuple[bool, Optional[str]]:
        """
        Validate input prompt before sending to LLM.
        
        Returns:
            (is_valid, error_message)
        """
        # Check 1: Length
        if len(prompt) > self.max_prompt_length:
            return False, f"Prompt too long: {len(prompt)} chars (max: {self.max_prompt_length})"
        
        if len(prompt) < self.min_prompt_length:
            return False, f"Prompt too short: {len(prompt)} chars (min: {self.min_prompt_length})"
        
        # Check 2: Format
        if not prompt.strip():
            return False, "Empty prompt"
        
        if '\x00' in prompt:
            return False, "Prompt contains null bytes"
        
        # Check 3: PII (optional)
        if self.enable_pii_detection:
            has_pii, masked_prompt = self._detect_and_mask_pii(prompt)
            if has_pii:
                # Log warning but don't reject
                # (product names shouldn't have PII, but if they do, mask it)
                return True, None, masked_prompt
        
        return True, None
    
    def _detect_and_mask_pii(self, text: str) -> Tuple[bool, str]:
        """
        Detect and mask PII in Thai/English text.
        Returns (has_pii, masked_text)
        """
        has_pii = False
        masked_text = text
        
        # Thai phone: 08x-xxx-xxxx or 06x-xxx-xxxx
        if re.search(r'0[689]\d{8}', text):
            masked_text = re.sub(r'0[689]\d{8}', '[PHONE]', masked_text)
            has_pii = True
        
        # Thai ID: 13 digits
        if re.search(r'\b\d{13}\b', text):
            masked_text = re.sub(r'\b\d{13}\b', '[ID]', masked_text)
            has_pii = True
        
        # Email
        if re.search(r'\b[\w\.-]+@[\w\.-]+\.\w+\b', text):
            masked_text = re.sub(r'\b[\w\.-]+@[\w\.-]+\.\w+\b', '[EMAIL]', masked_text)
            has_pii = True
        
        return has_pii, masked_text
    
    def validate_output(self, response: str) -> Tuple[bool, Optional[str], Optional[Dict]]:
        """
        Validate LLM response format.
        
        Returns:
            (is_valid, error_message, parsed_response)
        """
        # Check 1: Valid JSON
        try:
            parsed = json.loads(response)
        except json.JSONDecodeError as e:
            return False, f"Invalid JSON: {str(e)}", None
        
        # Check 2: Required fields
        if not isinstance(parsed, dict):
            return False, "Response must be a JSON object", None
        
        if "match_index" not in parsed:
            return False, "Missing required field: match_index", None
        
        # Check 3: Valid match_index
        match_idx = parsed["match_index"]
        if match_idx is not None:
            if not isinstance(match_idx, int):
                return False, f"match_index must be integer, got {type(match_idx)}", None
            
            if match_idx < 0:
                return False, f"match_index must be >= 0, got {match_idx}", None
        
        return True, None, parsed
```

---

### 3.3 Design Monitoring Layer

#### A. Define Metrics Schema

```sql
-- Table: ai_gateway_batch_logs
-- Purpose: Store aggregated metrics per batch job

CREATE TABLE IF NOT EXISTS catalog.schema.ai_gateway_batch_logs (
    -- Job Identification
    job_id STRING NOT NULL,
    job_name STRING,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP,
    duration_seconds INT,
    
    -- Batch Details
    category STRING,  -- e.g., "fresh_food"
    total_items INT,
    successful_items INT,
    failed_items INT,
    
    -- LLM Usage (Aggregated)
    total_requests INT,
    
    -- Per Model Metrics
    gpt4o_requests INT,
    gpt4o_prompt_tokens BIGINT,
    gpt4o_completion_tokens BIGINT,
    gpt4o_cost DECIMAL(10, 4),
    
    llama_requests INT,
    llama_prompt_tokens BIGINT,
    llama_completion_tokens BIGINT,
    llama_cost DECIMAL(10, 4),
    
    gemini_requests INT,
    gemini_prompt_tokens BIGINT,
    gemini_completion_tokens BIGINT,
    gemini_cost DECIMAL(10, 4),
    
    -- Totals
    total_prompt_tokens BIGINT,
    total_completion_tokens BIGINT,
    total_cost DECIMAL(10, 4),
    
    -- Performance
    avg_latency_ms INT,
    p50_latency_ms INT,
    p95_latency_ms INT,
    p99_latency_ms INT,
    
    -- Errors
    error_count INT,
    retry_count INT,
    timeout_count INT,
    
    -- Guardrails
    guardrail_violations INT,
    pii_detected_count INT,
    
    -- Results
    matches_found INT,
    no_matches INT,
    match_rate DECIMAL(5, 4),
    
    -- Metadata
    user STRING,
    cluster_id STRING,
    notebook_path STRING,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
PARTITIONED BY (DATE(start_time))
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true'
);
```

#### B. Design Dashboard Queries

```sql
-- Dashboard Query 1: Daily Cost Trend (Last 30 Days)
SELECT 
    DATE(start_time) as date,
    COUNT(*) as num_jobs,
    SUM(total_items) as items_processed,
    SUM(total_cost) as daily_cost,
    ROUND(SUM(total_cost) / SUM(total_items), 4) as cost_per_item,
    ROUND(AVG(duration_seconds) / 60, 1) as avg_duration_min
FROM catalog.schema.ai_gateway_batch_logs
WHERE start_time >= CURRENT_DATE - INTERVAL 30 DAYS
GROUP BY DATE(start_time)
ORDER BY date DESC;

-- Dashboard Query 2: Cost by Model (Last 7 Days)
SELECT 
    'GPT-4o' as model,
    SUM(gpt4o_requests) as total_requests,
    SUM(gpt4o_cost) as total_cost,
    ROUND(AVG(gpt4o_cost / NULLIF(gpt4o_requests, 0)), 4) as cost_per_request,
    ROUND(100.0 * SUM(gpt4o_cost) / SUM(total_cost), 2) as cost_percentage
FROM catalog.schema.ai_gateway_batch_logs
WHERE start_time >= CURRENT_DATE - INTERVAL 7 DAYS
UNION ALL
SELECT 
    'Llama-70B',
    SUM(llama_requests),
    SUM(llama_cost),
    ROUND(AVG(llama_cost / NULLIF(llama_requests, 0)), 4),
    ROUND(100.0 * SUM(llama_cost) / SUM(total_cost), 2)
FROM catalog.schema.ai_gateway_batch_logs
WHERE start_time >= CURRENT_DATE - INTERVAL 7 DAYS
UNION ALL
SELECT 
    'Gemini-2.5',
    SUM(gemini_requests),
    SUM(gemini_cost),
    ROUND(AVG(gemini_cost / NULLIF(gemini_requests, 0)), 4),
    ROUND(100.0 * SUM(gemini_cost) / SUM(total_cost), 2)
FROM catalog.schema.ai_gateway_batch_logs
WHERE start_time >= CURRENT_DATE - INTERVAL 7 DAYS;

-- Dashboard Query 3: Performance & Quality (Last 7 Days)
SELECT 
    DATE(start_time) as date,
    AVG(avg_latency_ms) as avg_latency,
    AVG(match_rate) as avg_match_rate,
    SUM(error_count) as total_errors,
    ROUND(100.0 * SUM(error_count) / SUM(total_requests), 2) as error_rate_pct
FROM catalog.schema.ai_gateway_batch_logs
WHERE start_time >= CURRENT_DATE - INTERVAL 7 DAYS
GROUP BY DATE(start_time)
ORDER BY date DESC;
```

---

### 3.4 Design Integration Layer

#### A. Create AI Gateway Client (Python SDK)

```python
# File: ai_gateway_client.py
# Purpose: Drop-in replacement for current FMAPI calls

from typing import Dict, List, Optional
import requests
import time
import json
from databricks.sdk import WorkspaceClient

class AIGatewayClient:
    """
    Client for Databricks AI Gateway - Product Matching Use Case
    Drop-in replacement for direct FMAPI calls with:
    - Automatic secret management
    - Built-in retry logic
    - Cost tracking
    - Error handling
    """
    
    def __init__(
        self,
        route_name: str,
        secret_scope: str = "product-matching-secrets",
        secret_key: str = "fmapi-key",
        max_retries: int = 3,
        timeout: int = 60
    ):
        self.route_name = route_name
        self.secret_scope = secret_scope
        self.secret_key = secret_key
        self.max_retries = max_retries
        self.timeout = timeout
        
        # Initialize Databricks client
        self.ws = WorkspaceClient()
        
        # Get API key from secrets
        self.api_key = self._get_secret()
        
        # Gateway endpoint
        self.gateway_url = f"https://{self.ws.config.host}/serving-endpoints/{route_name}/invocations"
    
    def _get_secret(self) -> str:
        """Retrieve API key from Databricks Secrets."""
        try:
            return dbutils.secrets.get(scope=self.secret_scope, key=self.secret_key)
        except Exception as e:
            raise RuntimeError(f"Failed to retrieve secret: {str(e)}")
    
    def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        max_tokens: int = 300,
        **kwargs
    ) -> Dict:
        """
        Send chat completion request with automatic retry.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Sampling temperature (0.0 = deterministic)
            max_tokens: Maximum tokens in response
            **kwargs: Additional model parameters
        
        Returns:
            Response dict with 'choices', 'usage', etc.
        """
        payload = {
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            **kwargs
        }
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        last_error = None
        for attempt in range(self.max_retries):
            try:
                response = requests.post(
                    self.gateway_url,
                    json=payload,
                    headers=headers,
                    timeout=self.timeout
                )
                
                # Check status
                if response.status_code == 200:
                    return response.json()
                elif response.status_code == 429:
                    # Rate limit - wait and retry
                    wait_time = 2 ** attempt  # Exponential backoff
                    time.sleep(wait_time)
                    continue
                elif response.status_code >= 500:
                    # Server error - retry
                    wait_time = 2 ** attempt
                    time.sleep(wait_time)
                    continue
                else:
                    # Client error - don't retry
                    response.raise_for_status()
            
            except requests.exceptions.Timeout:
                last_error = f"Request timeout after {self.timeout}s"
                if attempt < self.max_retries - 1:
                    time.sleep(2 ** attempt)
                    continue
            
            except requests.exceptions.RequestException as e:
                last_error = str(e)
                if attempt < self.max_retries - 1:
                    time.sleep(2 ** attempt)
                    continue
        
        # All retries failed
        raise RuntimeError(f"Failed after {self.max_retries} attempts: {last_error}")


# Usage in your existing code:
# Replace direct API calls with AI Gateway client

# ❌ OLD CODE:
# GATEWAY_API_KEY = "llm_gw_PqzEcpC6qJohXAVxTtEFZQWOwRjI4qTy"
# response = requests.post(
#     "https://api.cpaxtra.info/v1/standard/inference",
#     headers={"Authorization": f"Bearer {GATEWAY_API_KEY}"},
#     json={"messages": messages}
# )

# ✅ NEW CODE:
client = AIGatewayClient(route_name="product-matching-gpt4o")
response = client.chat_completion(messages=[
    {"role": "system", "content": "You are a product matching expert."},
    {"role": "user", "content": f"Match this product: {query_name}"}
])
```

---

## 📄 STEP 4: Document Architecture

### 4.1 Create Architecture Diagram (C4 Model)

Use diagrams.net or similar tool to create:

#### Level 1: System Context Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                    EXTERNAL SYSTEMS                              │
│                                                                  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │   OpenAI     │  │  Together AI │  │  Google AI   │         │
│  │   (GPT-4o)   │  │  (Llama-70B) │  │  (Gemini)    │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
└────────────┬────────────────┬────────────────┬──────────────────┘
             │                │                │
             │                │                │
             ▼                ▼                ▼
┌────────────────────────────────────────────────────────────────┐
│         DATABRICKS AI GATEWAY (New - To Be Built)             │
│                                                                │
│  • Route Management                                            │
│  • Guardrails                                                  │
│  • Monitoring                                                  │
│  • Cost Tracking                                               │
└────────────┬───────────────────────────────────────────────────┘
             │
             ▼
┌────────────────────────────────────────────────────────────────┐
│       PRODUCT MATCHING APPLICATION (Existing)                  │
│                                                                │
│  • Data Preparation (clean_utils.py)                          │
│  • Embedding Generation (embedding_utils.py)                  │
│  • Candidate Retrieval (retrieve_rerank.py)                   │
│  • LLM Matching (llm_match.py)                                │
│  • Ensemble Voting (llm_multivote_ensemble.py)                │
└────────────┬───────────────────────────────────────────────────┘
             │
             ▼
┌────────────────────────────────────────────────────────────────┐
│             DATA STORAGE (Databricks Delta)                    │
│                                                                │
│  • Product Catalog                                             │
│  • Competitor Products                                         │
│  • Matched Pairs                                               │
│  • AI Gateway Logs                                             │
└────────────────────────────────────────────────────────────────┘
```

#### Level 2: Container Diagram (AI Gateway Detail)

```
┌───────────────────────────────────────────────────────────────────┐
│                   DATABRICKS AI GATEWAY                           │
│                                                                   │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │ 1. ROUTING LAYER                                            │ │
│  │                                                              │ │
│  │  Route 1: product-matching-gpt4o                           │ │
│  │  Route 2: product-matching-llama                           │ │
│  │  Route 3: product-matching-gemini                          │ │
│  │                                                              │ │
│  │  • Endpoint mapping                                         │ │
│  │  • Load balancing (if needed)                              │ │
│  │  • Authentication (Service Principal)                       │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                             ↓                                     │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │ 2. GUARDRAILS LAYER                                         │ │
│  │                                                              │ │
│  │  Input Guardrails:                                          │ │
│  │  • Length validation (10-2000 chars)                       │ │
│  │  • Format validation                                        │ │
│  │  • Optional: PII detection                                 │ │
│  │                                                              │ │
│  │  Output Guardrails:                                         │ │
│  │  • JSON format validation                                   │ │
│  │  • Required fields check                                    │ │
│  │  • Auto-retry on format error                              │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                             ↓                                     │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │ 3. EXECUTION LAYER                                          │ │
│  │                                                              │ │
│  │  • Request to LLM endpoint                                  │ │
│  │  • Retry logic (3x, exponential backoff)                   │ │
│  │  • Timeout handling (60s)                                   │ │
│  │  • Error handling                                           │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                             ↓                                     │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │ 4. MONITORING LAYER                                         │ │
│  │                                                              │ │
│  │  Track:                                                      │ │
│  │  • Token usage (prompt + completion)                        │ │
│  │  • Cost per request                                         │ │
│  │  • Latency                                                  │ │
│  │  • Errors and retries                                       │ │
│  │                                                              │ │
│  │  Aggregate:                                                  │ │
│  │  • Per batch job (not per request)                         │ │
│  │  • Write to Delta table                                     │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                             ↓                                     │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │ 5. SECRET MANAGEMENT                                        │ │
│  │                                                              │ │
│  │  Databricks Secrets:                                        │ │
│  │  • Scope: product-matching-secrets                         │ │
│  │  • Keys: fmapi-key, openai-key, together-key, google-key  │ │
│  │  • Access: Service Principal only                          │ │
│  └─────────────────────────────────────────────────────────────┘ │
└───────────────────────────────────────────────────────────────────┘
```

### 4.2 Create Architecture Document

Write a comprehensive document covering:

```markdown
# AI Gateway Architecture Design Document

## 1. Executive Summary
- Project overview
- Key architectural decisions
- Timeline and milestones

## 2. Requirements Summary
- Functional requirements
- Non-functional requirements
- Constraints and assumptions

## 3. Current State Architecture
- As-is data flow
- Pain points
- Technical debt

## 4. Proposed Architecture
- To-be data flow
- Component descriptions
- Integration points

## 5. Design Decisions
- Route configuration rationale
- Guardrail strategy
- Monitoring approach
- Technology choices

## 6. Implementation Plan
- Week 1: Setup and configuration
- Week 2: Guardrails and monitoring
- Week 3: Integration and testing
- Week 4: Documentation and knowledge transfer

## 7. Security Considerations
- Secret management
- Access control
- Compliance (PDPA)

## 8. Operational Considerations
- Monitoring and alerting
- Troubleshooting
- Cost management

## 9. Risks and Mitigations
- Technical risks
- Schedule risks
- Operational risks

## 10. Success Criteria
- Measurable outcomes
- Acceptance criteria
```

---

## ✅ STEP 5: Validate & Get Sign-off

### 5.1 Design Review Checklist

Before presenting to stakeholders:

```markdown
## Pre-Review Checklist

### Completeness:
- [ ] All requirements from workshop mapped to architecture
- [ ] All components have detailed designs
- [ ] Integration points clearly defined
- [ ] Security considerations addressed
- [ ] Cost estimates included
- [ ] Timeline realistic and justified

### Quality:
- [ ] Diagrams clear and understandable
- [ ] Technical terms explained
- [ ] Alternatives considered and documented
- [ ] Risks identified with mitigations
- [ ] Dependencies called out

### Stakeholder-Specific:
- [ ] Non-technical summary for management
- [ ] Technical deep-dive for engineering
- [ ] Cost breakdown for finance
- [ ] Security review for compliance team

### Documentation:
- [ ] Architecture diagrams (C4 model)
- [ ] Component specifications
- [ ] API contracts
- [ ] Deployment plan
- [ ] Runbook outline
```

### 5.2 Design Review Meeting Structure

**Agenda (2 hours):**

```
1. Overview (15 mins)
   - Project context
   - Scope reminder
   - Key objectives

2. Current State Analysis (15 mins)
   - Pain points
   - Baseline metrics
   - Why AI Gateway?

3. Proposed Architecture (45 mins)
   - High-level design
   - Component deep-dives
   - Integration approach
   - Monitoring strategy

4. Implementation Plan (20 mins)
   - Week-by-week timeline
   - Resource requirements
   - Dependencies

5. Q&A and Feedback (20 mins)
   - Open discussion
   - Concerns and risks
   - Adjustments needed

6. Next Steps (5 mins)
   - Sign-off process
   - Action items
   - Follow-up meetings
```

### 5.3 Collect Feedback and Iterate

After design review:

```markdown
## Feedback Collection Template

### Feedback from: [Stakeholder Name]
### Role: [e.g., Data Science Lead]
### Date: [Date]

#### What works well:
- 
- 

#### Concerns:
- 
- 

#### Questions:
- 
- 

#### Requested changes:
- 
- 

#### Sign-off status:
- [ ] Approved as-is
- [ ] Approved with minor changes
- [ ] Requires significant revision
- [ ] Not approved

#### Action items:
- [ ] 
- [ ] 
```

---

## 📚 Architecture Artifacts

By end of Week 1, you should have:

### 1. Architecture Design Document (ADD)
- 30-50 pages
- Comprehensive coverage
- Diagrams and specifications

### 2. Requirements Traceability Matrix
- Excel/CSV format
- Maps requirements → architecture → implementation

### 3. C4 Architecture Diagrams
- Level 1: System Context
- Level 2: Container
- Level 3: Component (for complex parts)

### 4. API Specifications
- Route configurations (YAML)
- Client SDK interface
- Integration examples

### 5. Monitoring Schema
- Delta table DDL
- Dashboard queries
- Alert definitions

### 6. Implementation Plan
- Week-by-week breakdown
- Resource allocation
- Dependencies and risks

### 7. Cost Estimate
- Dev environment costs
- Production projections
- ROI analysis

---

## 🎯 Design Review Checklist

### Technical Review (Platform Engineering):
- [ ] Route configurations technically feasible
- [ ] Secret management approach secure
- [ ] Monitoring schema scalable
- [ ] Integration approach sound
- [ ] Performance requirements realistic

### Security Review (InfoSec):
- [ ] API keys properly secured
- [ ] Access control adequate
- [ ] Compliance requirements met (PDPA)
- [ ] Audit trail sufficient
- [ ] PII handling appropriate

### Business Review (Product/Finance):
- [ ] Solves stated business problems
- [ ] Cost-benefit justified
- [ ] Timeline acceptable
- [ ] Success criteria measurable
- [ ] Risks understood and acceptable

### Data Science Review (Users):
- [ ] Integration minimal disruption
- [ ] Preserves existing functionality
- [ ] Improves developer experience
- [ ] Monitoring provides needed visibility
- [ ] Documentation sufficient

---

## 🚀 Next Steps After Sign-off

Once architecture is approved:

### Week 2: Implementation Phase
1. Set up Databricks AI Gateway in Dev workspace
2. Configure 3 routes (GPT-4o, Llama, Gemini)
3. Implement secret management
4. Deploy basic guardrails

### Week 3: Integration Phase
1. Create AI Gateway client SDK
2. Update existing notebooks
3. Set up monitoring tables and dashboard
4. Integration testing

### Week 4: Finalization Phase
1. Documentation
2. Knowledge transfer sessions
3. Operational runbook
4. Handoff to support

---

**Document:** Architecture Design Approach  
**Version:** 1.0  
**Date:** January 14, 2026  
**Status:** Ready for Use  
**Next Action:** Start Step 1 - Understand Current State
