# Product Matching Pipeline - Workstream 2
## AI Gateway Integration for Product Matching Use Case

---

## Overview

This folder contains the complete **Workstream 2** implementation that integrates the AI Gateway (from Workstream 1) into the product matching pipeline.

**Key Integration:**
- Uses AI Gateway endpoints (Claude Haiku, Llama, Sonnet) for LLM matching
- Applies application-level guardrails (PII detection, token limits, cost control)
- Enhanced inference logging (24-field schema) for all LLM calls
- Maintains FAISS vector search + cross-encoder reranking from original pipeline

---

## Databricks Workspace Structure

```
/Workspace/AI Factory/match_freshfood/
├── test-guardrails-aigateway-setup/        ✅ Workstream 1 (Complete)
│   ├── 2-test-all-three-models-comparison.py
│   └── 5-inference-dashboard-queries.py
│
└── product-matching-pipeline/               🆕 Workstream 2 (NEW)
    ├── 0-setup-and-config.py               ← Central configuration
    ├── 1-clean-and-embed.py                ← Data cleaning & embedding
    ├── 2-retrieve-candidates.py            ← FAISS retrieval + reranking
    ├── 3-llm-matching-with-gateway.py      ← LLM matching with AI Gateway
    └── utils/
        ├── clean_utils.py                  ← Text cleaning functions
        ├── embedding_utils.py              ← Embedding generation
        └── retrieve_rerank.py              ← FAISS + cross-encoder utils
```

---

## Pipeline Flow

### 1. **Setup and Configuration** (`0-setup-and-config.py`)
**What it does:**
- Configures AI Gateway endpoints (Claude Haiku, Llama, Sonnet)
- Sets up guardrails (PII detection, token limits)
- Defines database and table configurations
- Loads inference logging functions (24-field schema)

**Run first:** This notebook must be run before all others (via `%run ./0-setup-and-config`)

---

### 2. **Clean and Embed** (`1-clean-and-embed.py`)
**What it does:**
- Loads source items (Makro) and competitor items (Lotuss)
- Cleans product descriptions (removes noise, normalizes text)
- Generates embeddings using `intfloat/multilingual-e5-small` (384-dim)
- Saves to `dev.t4_aa_items_mapping.stg_item_map_embeddings`

**Input:** Raw product data from item master tables  
**Output:** Cleaned text + embeddings in Delta table

---

### 3. **Retrieve Candidates** (`2-retrieve-candidates.py`)
**What it does:**
- Builds FAISS index from competitor embeddings
- For each source item, retrieves top-20 candidates (cosine similarity)
- Reranks to top-10 using cross-encoder (`BAAI/bge-reranker-v2-m3`)
- Saves to `dev.t4_aa_items_mapping.product_matching_candidates`

**Method:** 
- Stage 1: FAISS (fast vector search)
- Stage 2: Cross-encoder reranking (more accurate)

**Output:** Top-10 candidate matches per source item

---

### 4. **LLM Matching with AI Gateway** (`3-llm-matching-with-gateway.py`)
**What it does:**
- Loads candidates from previous step
- For each source item:
  1. Creates matching prompt with candidates
  2. **Validates guardrails** (PII, token limits, cost control)
  3. **Sends to AI Gateway** (Claude Haiku by default)
  4. Parses JSON response (matched_id, confidence, reason)
  5. **Logs to inference table** (24-field schema)
- Saves results to `dev.t4_aa_items_mapping.product_matching_llm_results`

**AI Gateway Integration:**
- ✅ Claude Haiku 4.5 (PRIMARY) - $0.25/$1.25 per 1M tokens
- ✅ Llama 3.3 70B (BACKUP) - $0.001/$0.001 per 1M tokens
- ✅ Claude Sonnet 4.5 (REFERENCE) - $3/$15 per 1M tokens

**Guardrails Applied:**
- PII Detection: 11 patterns (email, phone, Thai ID, addresses, etc.)
- Input limit: 4K chars (~1K tokens)
- Output limit: 300 tokens
- Candidate limit: 50 max per request

**Output:** 
- Matching results table with matched_id, confidence, reason
- Complete inference logs for monitoring and cost tracking

---

## Tables Created

| Table | Purpose | Schema Highlights |
|-------|---------|-------------------|
| `stg_item_map_embeddings` | Cleaned text + embeddings | item_id, item_desc, item_desc_cleaned, item_desc_embedding, entity_name |
| `product_matching_candidates` | Retrieved candidates | item_id, competitor_item_id, rerank_score, candidate_rank |
| `product_matching_llm_results` | LLM matching results | item_id, matched_id, confidence, reason, status |
| `product_matching_inference_log` | Unified inference logs | 24 fields (core, business, match, performance, tokens, cost, guardrails, raw) |

---

## How to Run

### Full Pipeline Execution:

```python
# 1. Run setup (included via %run in each notebook)
%run /Workspace/AI Factory/match_freshfood/product-matching-pipeline/0-setup-and-config

# 2. Clean data and generate embeddings
%run /Workspace/AI Factory/match_freshfood/product-matching-pipeline/1-clean-and-embed

# 3. Retrieve candidates using FAISS + reranking
%run /Workspace/AI Factory/match_freshfood/product-matching-pipeline/2-retrieve-candidates

# 4. Run LLM matching with AI Gateway
%run /Workspace/AI Factory/match_freshfood/product-matching-pipeline/3-llm-matching-with-gateway
```

### Or run notebooks individually in Databricks UI

---

## Key Features

### ✅ AI Gateway Integration (Workstream 1)
- Multi-model endpoints (Claude Haiku, Llama, Sonnet)
- Unified API interface via MLflow Deployments
- Cost tracking and monitoring

### ✅ Application-Level Guardrails
- **PII Detection:** Email, phone (Thai + international), Thai National ID, house numbers, postal codes, precise coordinates
- **Token Limits:** Max 1K input tokens, 300 output tokens
- **Candidate Limits:** Max 50 candidates per request
- **Cost Control:** Blocks oversized requests before API call

### ✅ Enhanced Inference Logging (24 Fields)
- **Core:** request_id, timestamp, endpoint_name, model_name
- **Business:** source_item_id, source_item_name, candidate_count
- **Match:** matched_product_id, match_confidence, match_status, json_parse_success
- **Performance:** status_code, execution_time_ms
- **Tokens:** input_tokens, output_tokens, total_tokens
- **Cost:** estimated_cost_usd
- **Guardrails:** guardrail_triggered
- **Raw:** request, response, error

### ✅ Vector Search (FAISS)
- Fast cosine similarity search
- 384-dim embeddings (`multilingual-e5-small`)
- Supports Thai language

### ✅ Cross-Encoder Reranking
- More accurate than embedding similarity alone
- `BAAI/bge-reranker-v2-m3` model
- Improves precision of candidate selection

---

## Configuration

### Default Settings (in `0-setup-and-config.py`):

```python
# AI Gateway
DEFAULT_ENDPOINT = "claude_haiku"  # Claude Haiku 4.5

# Guardrails
MAX_INPUT_CHARS = 4000    # ~1K tokens
MAX_OUTPUT_TOKENS = 300   # JSON response
MAX_CANDIDATES = 50       # Per request

# Database
DATABASE = "dev.t4_aa_items_mapping"

# Retrieval
SEARCH_K = 20   # FAISS retrieval
RERANK_K = 10   # Cross-encoder reranking
```

### To change endpoint:
In `3-llm-matching-with-gateway.py`, change:
```python
ENDPOINT_KEY = "llama_70b"  # or "claude_sonnet"
```

---

## Monitoring & Observability

### Query Inference Logs:

```sql
SELECT 
  endpoint_name,
  COUNT(*) as total_requests,
  AVG(execution_time_ms) as avg_latency_ms,
  SUM(estimated_cost_usd) as total_cost,
  SUM(CASE WHEN match_status = 'success' THEN 1 ELSE 0 END) as successful_matches
FROM dev.t4_aa_items_mapping.product_matching_inference_log
WHERE date >= CURRENT_DATE() - INTERVAL 7 DAYS
GROUP BY endpoint_name
```

### Dashboard Integration:
Use the same Lakeview dashboard from Workstream 1 - just point to `product_matching_inference_log` table.

---

## Cost Estimates

### Per 1000 Matching Requests:

| Endpoint | Cost per Request | Cost per 1K Requests | Use Case |
|----------|------------------|---------------------|----------|
| **Claude Haiku 4.5** | ~$0.00015 | ~$0.15 | PRIMARY - Fast + accurate |
| **Llama 3.3 70B** | ~$0.000001 | ~$0.001 | BACKUP - Ultra-low cost |
| **Claude Sonnet 4.5** | ~$0.00045 | ~$0.45 | REFERENCE - Highest accuracy |

**Recommended:** 80% Haiku + 20% Llama = ~$0.12 per 1K requests

---

## Differences from Original Pipeline

### What We Kept:
✅ FAISS vector search  
✅ Cross-encoder reranking  
✅ Embedding model (`multilingual-e5-small`)  
✅ Text cleaning utilities  
✅ Data preprocessing logic  

### What We Changed:
🔄 **LLM calls now go through AI Gateway** (was direct API calls)  
🔄 **Added guardrails** before all LLM requests  
🔄 **Enhanced logging** with 24-field schema  
🔄 **Unified inference table** for all endpoints  
🔄 **Cost tracking** for every request  

### What We Removed:
❌ OSS model hosting (Typhoon) - not required per Workstream 2 scope  
❌ Direct model API calls - replaced with AI Gateway  

---

## Next Steps

### For Production:

1. **Remove test limits:**
   - In `3-llm-matching-with-gateway.py`, remove `.limit(10)`
   - Process full dataset

2. **Set up monitoring alerts:**
   - Cost threshold: >$5/hour
   - Error rate: >5%
   - Latency: >3s p95

3. **Enable automated runs:**
   - Schedule notebooks via Databricks Jobs
   - Set up incremental processing

4. **Expand to evaluation:**
   - Implement gold label comparison
   - Track accuracy metrics
   - A/B test different endpoints

5. **Dashboard enhancement:**
   - Add product matching specific KPIs
   - Match quality trends
   - Category-level performance

---

## Support

**Databricks Workspace:** adb-7239123691674759.19.azuredatabricks.net  
**Notebooks Location:** `/Workspace/AI Factory/match_freshfood/product-matching-pipeline/`  
**Database:** `dev.t4_aa_items_mapping`  

**Key Resources:**
- Workstream 1 KT Presentation: `AI_Gateway_KT_Presentation.md`
- Workstream 1 Notebooks: `/Workspace/AI Factory/match_freshfood/test-guardrails-aigateway-setup/`

---

## Summary

✅ **Complete product matching pipeline** with AI Gateway integration  
✅ **4 notebooks** uploaded to Databricks workspace  
✅ **3 utility modules** for reusable functions  
✅ **Guardrails enabled** for PII, cost control, and safety  
✅ **Enhanced logging** for monitoring and cost tracking  
✅ **FAISS + cross-encoder** for efficient candidate retrieval  
✅ **Multi-model support** (Claude Haiku, Llama, Sonnet)  

**Workstream 2 Status: COMPLETE** ✅
