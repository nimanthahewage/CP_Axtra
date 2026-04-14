# 🏗️ Technical Architecture - Item Mapping with AI Gateway

## Architecture Overview

This document provides detailed technical architecture diagrams for the CP-Axtra Item Mapping solution with AI Gateway integration.

---

## 1. Current Architecture (As-Is)

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                         CURRENT ARCHITECTURE (MVP2)                           │
└──────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│  DATA LAYER                                                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌────────────────────────┐        ┌─────────────────────────────────┐     │
│  │ Source Tables          │        │ Embedding Storage               │     │
│  │ • makro.f_daily_       │───────▶│ dev.t4_aa_items_mapping.       │     │
│  │   competitor_item_     │        │   stg_item_map_embeddings      │     │
│  │   location             │        │ • item_id                       │     │
│  │ • makro.ma_product_    │        │ • entity_name                   │     │
│  │   master               │        │ • item_desc                     │     │
│  └────────────────────────┘        │ • item_desc_cleaned             │     │
│                                    │ • item_desc_embedding (384 dim) │     │
│                                    └─────────────────────────────────┘     │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  PROCESSING LAYER                                                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  STAGE 1: Data Preprocessing (clean_utils.py)                       │   │
│  │  ┌────────────────────────────────────────────────────────────────┐ │   │
│  │  │ Thai Text Cleaning:                                             │ │   │
│  │  │ • Remove units & sizes (500กรัม, 1KG, etc.)                    │ │   │
│  │  │ • Remove pack indicators (แพ็ค6, x10)                          │ │   │
│  │  │ • Remove sale/promo words (ลดราคา)                             │ │   │
│  │  │ • Remove hash codes (#120, ST13)                                │ │   │
│  │  │ • Normalize whitespace                                          │ │   │
│  │  │                                                                  │ │   │
│  │  │ Input:  "CP ไก่สดชิ้นเต็ม 1 กก. แพ็ค 2 ลดราคา #120"           │ │   │
│  │  │ Output: "CP ไก่สดชิ้นเต็ม"                                     │ │   │
│  │  └────────────────────────────────────────────────────────────────┘ │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                         │
│                                    ▼                                         │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  STAGE 2: Embedding Generation (embedding_utils.py)                 │   │
│  │  ┌────────────────────────────────────────────────────────────────┐ │   │
│  │  │ Model: intfloat/multilingual-e5-small                          │ │   │
│  │  │ • 384 dimensions                                                │ │   │
│  │  │ • Max sequence length: 256 tokens                               │ │   │
│  │  │ • Normalized embeddings (L2 norm = 1)                           │ │   │
│  │  │ • Batch size: 128                                               │ │   │
│  │  │ • Prefix: "passage: {text}"                                     │ │   │
│  │  │                                                                  │ │   │
│  │  │ Input:  "CP ไก่สดชิ้นเต็ม"                                     │ │   │
│  │  │ Output: [0.023, -0.145, 0.089, ..., 0.012] (384 dims)          │ │   │
│  │  └────────────────────────────────────────────────────────────────┘ │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                         │
│                                    ▼                                         │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  STAGE 3: Retrieval & Reranking (retrieve_rerank.py)                │   │
│  │  ┌────────────────────────────────────────────────────────────────┐ │   │
│  │  │ Step 3a: FAISS Retrieval                                        │ │   │
│  │  │ • IndexFlatIP (inner product on normalized vectors)             │ │   │
│  │  │ • In-memory index (not persistent) ⚠️                           │ │   │
│  │  │ • Retrieve top-k candidates (k=15-20)                           │ │   │
│  │  │ • Cosine similarity scores                                      │ │   │
│  │  └────────────────────────────────────────────────────────────────┘ │   │
│  │                              │                                       │   │
│  │                              ▼                                       │   │
│  │  ┌────────────────────────────────────────────────────────────────┐ │   │
│  │  │ Step 3b: Cross-Encoder Reranking                                │ │   │
│  │  │ • Model: BAAI/bge-reranker-v2-m3                                │ │   │
│  │  │ • Re-score all retrieved pairs                                  │ │   │
│  │  │ • Output: Top 5 candidates with rerank scores                   │ │   │
│  │  └────────────────────────────────────────────────────────────────┘ │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                         │
│                                    ▼                                         │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  STAGE 4: LLM Matching (llm_match.py)                               │   │
│  │  ┌────────────────────────────────────────────────────────────────┐ │   │
│  │  │ Direct API Calls to FMAPI Gateway ⚠️                            │ │   │
│  │  │ • URL: https://api.cpaxtra.info/v1/standard/inference          │ │   │
│  │  │ • Hardcoded API Key ⚠️ SECURITY RISK                            │ │   │
│  │  │ • No guardrails (PII, prompt injection) ⚠️                      │ │   │
│  │  │                                                                  │ │   │
│  │  │ Models Used:                                                     │ │   │
│  │  │ 1. GPT-4o (vendor: openai)                                      │ │   │
│  │  │ 2. Llama-3.3-70B (vendor: together)                             │ │   │
│  │  │ 3. Gemini-2.5-flash (vendor: google)                            │ │   │
│  │  │                                                                  │ │   │
│  │  │ Checkpointing:                                                   │ │   │
│  │  │ • Save every 50-100 requests to CSV                             │ │   │
│  │  │ • Resume from checkpoint if interrupted                          │ │   │
│  │  │                                                                  │ │   │
│  │  │ Cost Tracking:                                                   │ │   │
│  │  │ • Manual calculation in code                                    │ │   │
│  │  │ • Logged to result CSV                                          │ │   │
│  │  └────────────────────────────────────────────────────────────────┘ │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                         │
│                                    ▼                                         │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  STAGE 5: Ensemble Decisioning (llm_multivote_ensemble.py)          │   │
│  │  ┌────────────────────────────────────────────────────────────────┐ │   │
│  │  │ Bayesian Voting Algorithm:                                      │ │   │
│  │  │                                                                  │ │   │
│  │  │ Step 1: Does a match exist?                                     │ │   │
│  │  │   P(match | observations) > threshold                           │ │   │
│  │  │                                                                  │ │   │
│  │  │   Using:                                                         │ │   │
│  │  │   • Prior: P(match) = 0.15-0.20 (historical match rate)         │ │   │
│  │  │   • Sensitivity: P(non-null | match) per model                  │ │   │
│  │  │   • Specificity: P(null | no-match) per model                   │ │   │
│  │  │                                                                  │ │   │
│  │  │ Step 2: Which item is the match?                                │ │   │
│  │  │   Weighted voting among non-null predictions                    │ │   │
│  │  │   Weight = P(correct | match) for each model                    │ │   │
│  │  │                                                                  │ │   │
│  │  │ Model Performance (Fresh Food):                                 │ │   │
│  │  │   GPT-4o:     Acc=0.78, Sens=0.89, Spec=0.84                   │ │   │
│  │  │   Llama-70B:  Acc=0.76, Sens=0.83, Spec=0.92                   │ │   │
│  │  │   Gemini-2.5: Acc=0.80, Sens=0.91, Spec=0.79                   │ │   │
│  │  └────────────────────────────────────────────────────────────────┘ │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  OUTPUT LAYER                                                                │
├─────────────────────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  Validated Product Mapping Table                                    │   │
│  │  ┌────────────────────────────────────────────────────────────────┐ │   │
│  │  │ entity_name │ item_id │ product_name │ competitor_name │ ...    │ │   │
│  │  │ makro       │ 12345   │ CP Chicken   │ lotuss          │ ...    │ │   │
│  │  │ makro       │ 67890   │ Fresh Pork   │ lotuss          │ ...    │ │   │
│  │  └────────────────────────────────────────────────────────────────┘ │   │
│  │                                                                      │   │
│  │  Columns:                                                            │   │
│  │  • entity_name, item_id, product_name                               │   │
│  │  • competitor_name, competitor_item_id, competitor_product_name     │   │
│  │  • has_match (boolean)                                              │   │
│  │  • posterior_match (probability)                                    │   │
│  │  • api_text (LLM response)                                          │   │
│  │  • cost_usd                                                          │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Target Architecture (To-Be)

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                    TARGET ARCHITECTURE (with AI Gateway)                      │
└──────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│  DATA LAYER                                                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│  ┌────────────────────────┐        ┌─────────────────────────────────┐     │
│  │ Source Tables (Delta)  │        │ Databricks Vector Search        │     │
│  │ • catalog.schema.      │───────▶│ • Managed endpoint              │     │
│  │   items_master         │        │ • Delta Sync (auto-update)      │     │
│  │ • Raw product data     │        │ • Persistent storage            │     │
│  └────────────────────────┘        │ • 10M+ vectors at scale         │     │
│                                    │ • Sub-second query latency       │     │
│                                    └─────────────────────────────────┘     │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  PROCESSING LAYER (MLflow Tracked)                                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  STAGE 1: Data Preprocessing (clean_utils.py)                       │   │
│  │  ✅ No changes needed - production ready                             │   │
│  │  📊 MLflow: Log preprocessing metrics                                │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                         │
│                                    ▼                                         │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  STAGE 2: Embedding Generation                                       │   │
│  │  🔄 Enhanced: Databricks Model Serving endpoint                      │   │
│  │  📊 MLflow: Track embedding model versions                           │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                         │
│                                    ▼                                         │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  STAGE 3: Retrieval & Reranking                                      │   │
│  │  ┌────────────────────────────────────────────────────────────────┐ │   │
│  │  │ ✅ NEW: Databricks Vector Search API                            │ │   │
│  │  │ • Persistent, scalable storage                                  │ │   │
│  │  │ • Automatic sync with source Delta tables                       │ │   │
│  │  │ • Built-in filtering (entity_name, category, etc.)              │ │   │
│  │  │ • Retrieve top-k with metadata                                  │ │   │
│  │  └────────────────────────────────────────────────────────────────┘ │   │
│  │                              │                                       │   │
│  │                              ▼                                       │   │
│  │  ┌────────────────────────────────────────────────────────────────┐ │   │
│  │  │ Cross-Encoder Reranking (unchanged)                             │ │   │
│  │  │ 📊 MLflow: Track reranker performance                           │ │   │
│  │  └────────────────────────────────────────────────────────────────┘ │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                         │
│                                    ▼                                         │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  STAGE 4: LLM Matching (ENHANCED)                                    │   │
│  │                                                                       │   │
│  │       ┌─────────────────────────────────────────────────────┐       │   │
│  │       │      DATABRICKS AI GATEWAY                           │       │   │
│  │       │  ┌─────────────────────────────────────────────────┐│       │   │
│  │       │  │  🛡️ GUARDRAILS LAYER                            ││       │   │
│  │       │  │  ┌─────────────────────────────────────────────┐││       │   │
│  │       │  │  │ 1. PII Detection & Masking                  │││       │   │
│  │       │  │  │    • Thai phone: 08x-xxx-xxxx → [PHONE]     │││       │   │
│  │       │  │  │    • Thai ID: 13 digits → [ID]              │││       │   │
│  │       │  │  │    • Email → [EMAIL]                        │││       │   │
│  │       │  │  │                                              │││       │   │
│  │       │  │  │ 2. Prompt Injection Detection               │││       │   │
│  │       │  │  │    • "ignore previous instructions"         │││       │   │
│  │       │  │  │    • "system: you are now"                  │││       │   │
│  │       │  │  │    • Pattern-based detection                │││       │   │
│  │       │  │  │                                              │││       │   │
│  │       │  │  │ 3. Rate Limiting                            │││       │   │
│  │       │  │  │    • Per user: 100 req/min                  │││       │   │
│  │       │  │  │    • Per endpoint: 1000 req/min             │││       │   │
│  │       │  │  │                                              │││       │   │
│  │       │  │  │ 4. Content Filtering                        │││       │   │
│  │       │  │  │    • Input token limit: 4096                │││       │   │
│  │       │  │  │    • Output token limit: 1024               │││       │   │
│  │       │  │  └─────────────────────────────────────────────┘││       │   │
│  │       │  └─────────────────────────────────────────────────┘│       │   │
│  │       │  │  📊 OBSERVABILITY LAYER                          │       │   │
│  │       │  │  ┌─────────────────────────────────────────────┐│       │   │
│  │       │  │  │ Request/Response Logging                    ││       │   │
│  │       │  │  │ • Full payload to Delta tables              ││       │   │
│  │       │  │  │ • Timestamp, user_id, endpoint              ││       │   │
│  │       │  │  │                                              ││       │   │
│  │       │  │  │ Token Usage Tracking                        ││       │   │
│  │       │  │  │ • Prompt tokens, completion tokens          ││       │   │
│  │       │  │  │ • Real-time cost calculation                ││       │   │
│  │       │  │  │                                              ││       │   │
│  │       │  │  │ Latency Monitoring                          ││       │   │
│  │       │  │  │ • p50, p95, p99 latencies                   ││       │   │
│  │       │  │  │ • Per-endpoint breakdown                    ││       │   │
│  │       │  │  └─────────────────────────────────────────────┘│       │   │
│  │       │  └─────────────────────────────────────────────────┘       │   │
│  │       │  │  🔐 CREDENTIAL MANAGEMENT                        │       │   │
│  │       │  │  • Databricks Secrets (scope: ai-gateway)       │       │   │
│  │       │  │  • Automatic key rotation                       │       │   │
│  │       │  │  • Audit logging                                │       │   │
│  │       │  └─────────────────────────────────────────────────┘       │   │
│  │       └──────────────────────┬──────────────────────────────       │   │
│  │                              │                                      │   │
│  │       ┌──────────────────────▼──────────────────────────────┐      │   │
│  │       │  MODEL ROUTER (Smart Routing)                       │      │   │
│  │       │  ┌─────────────────────────────────────────────────┐│      │   │
│  │       │  │ If query_complexity == "simple":                ││      │   │
│  │       │  │   → Route to Llama-3.3-70B (cheaper)            ││      │   │
│  │       │  │ If query_complexity == "complex":               ││      │   │
│  │       │  │   → Route to GPT-4o (higher accuracy)           ││      │   │
│  │       │  │                                                  ││      │   │
│  │       │  │ Fallback logic:                                 ││      │   │
│  │       │  │   Primary → Secondary → Tertiary                ││      │   │
│  │       │  │   (If one fails, try next in rotation)          ││      │   │
│  │       │  └─────────────────────────────────────────────────┘│      │   │
│  │       └─────────────────────────────────────────────────────┘      │   │
│  │                              │                                      │   │
│  │       ┌──────────────────────▼──────────────────────────────┐      │   │
│  │       │  MODEL ENDPOINTS                                     │      │   │
│  │       │  ┌────────────┐  ┌────────────┐  ┌────────────┐    │      │   │
│  │       │  │  GPT-4o    │  │ Llama-3.3  │  │ Gemini-2.5 │    │      │   │
│  │       │  │  (OpenAI)  │  │ (Together) │  │ (Google)   │    │      │   │
│  │       │  │            │  │            │  │            │    │      │   │
│  │       │  │ Cost/1M:   │  │ Cost/1M:   │  │ Cost/1M:   │    │      │   │
│  │       │  │ $2.50 in   │  │ $0.88      │  │ $0.075 in  │    │      │   │
│  │       │  │ $10.00 out │  │            │  │ $0.30 out  │    │      │   │
│  │       │  └────────────┘  └────────────┘  └────────────┘    │      │   │
│  │       │                                                      │      │   │
│  │       │  ┌─────────────────────────────────────────────┐   │      │   │
│  │       │  │  OSS Models (Future)                        │   │      │   │
│  │       │  │  • Typhoon (Thai-optimized)                 │   │      │   │
│  │       │  │  • Self-hosted on Databricks                │   │      │   │
│  │       │  └─────────────────────────────────────────────┘   │      │   │
│  │       └─────────────────────────────────────────────────────┘      │   │
│  │                                                                      │   │
│  │  📊 MLflow Integration:                                              │   │
│  │  • Track all LLM calls with parameters                              │   │
│  │  • Log cost, latency, token usage per request                       │   │
│  │  • Compare model performance over time                              │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                         │
│                                    ▼                                         │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  STAGE 5: Ensemble Decisioning (unchanged)                           │   │
│  │  📊 MLflow: Track ensemble accuracy, sensitivity, specificity        │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  MONITORING & EVALUATION LAYER                                              │
├─────────────────────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  REAL-TIME MONITORING DASHBOARD (Databricks SQL)                    │   │
│  │  ┌────────────────────────────────────────────────────────────────┐ │   │
│  │  │ Panel 1: Cost Tracking                                          │ │   │
│  │  │ • Cost per endpoint (hourly/daily/monthly)                      │ │   │
│  │  │ • Cost per user/project                                         │ │   │
│  │  │ • Budget burn rate (with alerts)                                │ │   │
│  │  │                                                                  │ │   │
│  │  │ Panel 2: Usage Metrics                                          │ │   │
│  │  │ • Requests per minute/hour                                      │ │   │
│  │  │ • Token usage distribution                                      │ │   │
│  │  │ • User activity heatmap                                         │ │   │
│  │  │                                                                  │ │   │
│  │  │ Panel 3: Performance Metrics                                    │ │   │
│  │  │ • Latency (p50, p95, p99)                                       │ │   │
│  │  │ • Error rate                                                    │ │   │
│  │  │ • Match accuracy (daily)                                        │ │   │
│  │  │                                                                  │ │   │
│  │  │ Panel 4: Guardrail Alerts                                       │ │   │
│  │  │ • PII detections (count, user)                                  │ │   │
│  │  │ • Prompt injection attempts                                     │ │   │
│  │  │ • Rate limit violations                                         │ │   │
│  │  └────────────────────────────────────────────────────────────────┘ │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  MLFLOW EXPERIMENT TRACKING                                          │   │
│  │  • Experiment: /product-matching/fresh-food                          │   │
│  │  • Runs: Auto-logged for each pipeline execution                     │   │
│  │  • Metrics: precision, recall, F1, cost, latency                     │   │
│  │  • Artifacts: results CSVs, model checkpoints                        │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  ONLINE EVALUATION FRAMEWORK (Future)                                │   │
│  │  • A/B testing: Single model vs. Ensemble                            │   │
│  │  • Human-in-the-loop validation                                      │   │
│  │  • Champion/Challenger model strategy                                │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Data Flow Diagram

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                         END-TO-END DATA FLOW                                  │
└──────────────────────────────────────────────────────────────────────────────┘

Step 1: Data Ingestion
───────────────────────
┌──────────────┐
│ Raw Product  │
│ Data         │
│ (Makro,      │
│  Lotus's,    │
│  Competitors)│
└──────┬───────┘
       │
       │ Spark ETL
       ▼
┌──────────────┐
│ Delta Table  │
│ (Bronze)     │
└──────┬───────┘
       │
       │ Clean & normalize
       ▼
┌──────────────┐
│ Delta Table  │
│ (Silver)     │
│ • Cleaned    │
│   text       │
└──────┬───────┘
       │
       │ Generate embeddings
       ▼
┌──────────────┐
│ Delta Table  │
│ (Gold)       │
│ • With       │
│   embeddings │
└──────┬───────┘
       │
       │ Delta Sync
       ▼
┌──────────────┐
│ Vector Search│
│ Index        │
└──────────────┘


Step 2: Matching Query
──────────────────────
┌──────────────┐
│ Query Item   │
│ "CP Chicken" │
└──────┬───────┘
       │
       │ 1. Clean text
       ▼
┌──────────────┐
│ "CP Chicken" │ (cleaned)
└──────┬───────┘
       │
       │ 2. Generate embedding
       ▼
┌──────────────┐
│ [0.02, ...]  │ (384-dim vector)
└──────┬───────┘
       │
       │ 3. Vector search (top 20)
       ▼
┌──────────────────────────────────┐
│ Candidates from Vector Search    │
│ 1. Lotuss Chicken Breast 500g    │
│ 2. Makro Fresh Chicken Wings     │
│ 3. ...                            │
│ 20. ...                           │
└──────┬───────────────────────────┘
       │
       │ 4. Rerank (top 5)
       ▼
┌──────────────────────────────────┐
│ Top 5 Candidates (reranked)      │
│ 1. Lotuss Chicken Breast (0.92)  │
│ 2. Makro Chicken Breast (0.87)   │
│ 3. ...                            │
└──────┬───────────────────────────┘
       │
       │ 5. LLM Matching (3 models)
       ▼
┌──────────────────────────────────────────┐
│ LLM Predictions                          │
│ • GPT-4o:     "1. Lotuss Chicken Breast" │
│ • Llama-70B:  "1. Lotuss Chicken Breast" │
│ • Gemini-2.5: "2. Makro Chicken Breast"  │
└──────┬───────────────────────────────────┘
       │
       │ 6. Ensemble voting
       ▼
┌──────────────────────────────────┐
│ Final Decision                   │
│ • has_match: TRUE                │
│ • matched_item: "Lotuss Chicken  │
│   Breast"                        │
│ • confidence: 0.85               │
│ • cost_usd: 0.003                │
└──────────────────────────────────┘


Step 3: Monitoring Data Flow
────────────────────────────
┌──────────────────────┐
│ AI Gateway           │
│ (every API call)     │
└──────┬───────────────┘
       │
       │ Async logging
       ▼
┌──────────────────────────────────┐
│ Observability Delta Table        │
│ • request_id                     │
│ • timestamp                      │
│ • user_id, endpoint              │
│ • prompt (masked)                │
│ • response                       │
│ • prompt_tokens, completion_...  │
│ • cost_usd                       │
│ • latency_ms                     │
│ • guardrail_triggers             │
└──────┬───────────────────────────┘
       │
       │ Aggregation (5 min window)
       ▼
┌──────────────────────────────────┐
│ Monitoring Dashboard             │
│ (Databricks SQL)                 │
│ • Real-time cost metrics         │
│ • Usage trends                   │
│ • Performance alerts             │
└──────────────────────────────────┘
```

---

## 4. Security Architecture

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                         SECURITY & COMPLIANCE                                 │
└──────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│  LAYER 1: Data Protection                                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────┐    │
│  │  PII Detection & Masking (Thai Language)                           │    │
│  │  ┌──────────────────────────────────────────────────────────────┐ │    │
│  │  │ Patterns Detected:                                            │ │    │
│  │  │ • Thai Phone: 0[689]\d{8}          → [PHONE]                 │ │    │
│  │  │ • Thai ID Card: \d{13}              → [ID]                    │ │    │
│  │  │ • Email: [a-z0-9]+@[a-z0-9]+\.[a-z]+ → [EMAIL]               │ │    │
│  │  │ • Thai Address: (partial matching)  → [ADDRESS]              │ │    │
│  │  │                                                               │ │    │
│  │  │ Example:                                                      │ │    │
│  │  │ Input:  "สั่งของไปที่ 0812345678"                            │ │    │
│  │  │ Output: "สั่งของไปที่ [PHONE]"                               │ │    │
│  │  └──────────────────────────────────────────────────────────────┘ │    │
│  └────────────────────────────────────────────────────────────────────┘    │
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────┐    │
│  │  Data Encryption                                                   │    │
│  │  • At rest: Delta tables encrypted (Databricks managed keys)      │    │
│  │  • In transit: TLS 1.3 for all API calls                          │    │
│  │  • Embeddings: Not considered sensitive (encrypted by default)    │    │
│  └────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│  LAYER 2: Access Control                                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────┐    │
│  │  Databricks Secrets (ai-gateway scope)                             │    │
│  │  ┌──────────────────────────────────────────────────────────────┐ │    │
│  │  │ Key                    │ Value (redacted)                     │ │    │
│  │  │ ────────────────────── │ ──────────────────────────────────── │ │    │
│  │  │ fmapi-key              │ llm_gw_**********************        │ │    │
│  │  │ openai-api-key         │ sk-**********************           │ │    │
│  │  │ together-api-key       │ **********************             │ │    │
│  │  │ google-api-key         │ **********************             │ │    │
│  │  └──────────────────────────────────────────────────────────────┘ │    │
│  │                                                                    │    │
│  │  Access Control:                                                   │    │
│  │  • READ: data-scientists, ml-engineers                            │    │
│  │  • WRITE/MANAGE: platform-admins only                             │    │
│  │  • Audit log: All secret access logged                            │    │
│  └────────────────────────────────────────────────────────────────────┘    │
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────┐    │
│  │  Role-Based Access Control (RBAC)                                 │    │
│  │  ┌──────────────────────────────────────────────────────────────┐ │    │
│  │  │ Role                │ Permissions                            │ │    │
│  │  │ ───────────────────│ ────────────────────────────────────── │ │    │
│  │  │ Data Scientist      │ • Query AI Gateway                    │ │    │
│  │  │                     │ • Read monitoring dashboards          │ │    │
│  │  │                     │ • No secret access                    │ │    │
│  │  │                     │                                        │ │    │
│  │  │ ML Engineer         │ • Query AI Gateway                    │ │    │
│  │  │                     │ • Read/Write MLflow experiments       │ │    │
│  │  │                     │ • Read secrets (runtime only)         │ │    │
│  │  │                     │                                        │ │    │
│  │  │ Platform Admin      │ • Full access to AI Gateway config    │ │    │
│  │  │                     │ • Manage secrets                      │ │    │
│  │  │                     │ • View all audit logs                 │ │    │
│  │  └──────────────────────────────────────────────────────────────┘ │    │
│  └────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│  LAYER 3: Threat Protection                                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────┐    │
│  │  Prompt Injection Detection                                        │    │
│  │  ┌──────────────────────────────────────────────────────────────┐ │    │
│  │  │ Blocked Patterns:                                             │ │    │
│  │  │ • "ignore previous instructions"                              │ │    │
│  │  │ • "disregard all prior"                                       │ │    │
│  │  │ • "forget everything"                                         │ │    │
│  │  │ • "system: you are now"                                       │ │    │
│  │  │ • "new instructions:"                                         │ │    │
│  │  │                                                               │ │    │
│  │  │ Action: Request blocked, user notified, incident logged       │ │    │
│  │  └──────────────────────────────────────────────────────────────┘ │    │
│  └────────────────────────────────────────────────────────────────────┘    │
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────┐    │
│  │  Rate Limiting                                                     │    │
│  │  ┌──────────────────────────────────────────────────────────────┐ │    │
│  │  │ Limits:                                                       │ │    │
│  │  │ • Per user:      100 requests/minute                          │ │    │
│  │  │ • Per endpoint:  1000 requests/minute                         │ │    │
│  │  │ • Burst limit:   150 requests/minute (5 sec window)           │ │    │
│  │  │                                                               │ │    │
│  │  │ Action on violation: 429 response, exponential backoff        │ │    │
│  │  └──────────────────────────────────────────────────────────────┘ │    │
│  └────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│  LAYER 4: Audit & Compliance                                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────┐    │
│  │  Audit Logging (Delta Table: audit_logs)                          │    │
│  │  ┌──────────────────────────────────────────────────────────────┐ │    │
│  │  │ timestamp │ user_id │ action │ resource │ status │ details   │ │    │
│  │  │ ──────────│─────────│────────│──────────│────────│───────────│ │    │
│  │  │ 2026-...  │ alice   │ QUERY  │ gpt4o    │ 200    │ {...}     │ │    │
│  │  │ 2026-...  │ bob     │ PII    │ guard    │ BLOCK  │ {...}     │ │    │
│  │  │ 2026-...  │ admin   │ SECRET │ fmapi    │ READ   │ {...}     │ │    │
│  │  └──────────────────────────────────────────────────────────────┘ │    │
│  │                                                                    │    │
│  │  Retention: 90 days (hot), 365 days (cold storage)                │    │
│  └────────────────────────────────────────────────────────────────────┘    │
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────┐    │
│  │  Compliance                                                        │    │
│  │  • PDPA (Personal Data Protection Act, Thailand)                  │    │
│  │  • Internal data handling policies                                │    │
│  │  • Regular security audits (quarterly)                            │    │
│  └────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 5. Cost Optimization Strategy

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                    COST OPTIMIZATION ARCHITECTURE                             │
└──────────────────────────────────────────────────────────────────────────────┘

Strategy 1: Smart Model Routing
────────────────────────────────

┌─────────────────────────────────────────────────────┐
│ Request                                             │
│ "Match: CP Chicken vs 5 candidates"                 │
└────────────────────┬────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────┐
│ Complexity Analyzer                                 │
│ • Number of candidates: 5                           │
│ • Text length: Short                                │
│ • Product category: Simple (chicken)                │
│ → Complexity: LOW                                   │
└────────────────────┬────────────────────────────────┘
                     │
         ┌───────────┴───────────┐
         ▼                       ▼
┌─────────────────┐     ┌─────────────────┐
│ Low Complexity  │     │ High Complexity │
│ → Llama-3.3-70B │     │ → GPT-4o        │
│ Cost: $0.88/1M  │     │ Cost: $2.50/1M  │
└─────────────────┘     └─────────────────┘

Expected Savings: 40-60%


Strategy 2: Response Caching
─────────────────────────────

┌─────────────────────────────────────────────────────┐
│ Request                                             │
│ "Match: CP Chicken 1kg"                             │
└────────────────────┬────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────┐
│ Cache Lookup (Redis/Delta)                          │
│ Key: hash(prompt + candidates)                      │
│ TTL: 24 hours                                       │
└────────────────────┬────────────────────────────────┘
                     │
         ┌───────────┴───────────┐
         ▼                       ▼
┌─────────────────┐     ┌─────────────────┐
│ Cache HIT       │     │ Cache MISS      │
│ → Return cached │     │ → Call LLM      │
│ Cost: $0        │     │ Cost: $0.003    │
└─────────────────┘     └─────┬───────────┘
                               │
                               ▼
                     ┌─────────────────┐
                     │ Store in cache  │
                     └─────────────────┘

Expected Savings: 20-30%


Strategy 3: Batch Processing
─────────────────────────────

┌─────────────────────────────────────────────────────┐
│ Sequential Processing (Current)                     │
│ Request 1 → Response 1 (300ms)                      │
│ Request 2 → Response 2 (300ms)                      │
│ Request 3 → Response 3 (300ms)                      │
│ Total: 900ms, 3 API calls                           │
└─────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────┐
│ Batch Processing (Future)                           │
│ Requests 1-10 → Batch API call → Responses 1-10     │
│ Total: 400ms, 1 API call                            │
│ Cost: 50% discount for batch                        │
└─────────────────────────────────────────────────────┘

Expected Savings: 15-25%


Strategy 4: Prompt Optimization
────────────────────────────────

┌──────────────────────────────────────────────────────┐
│ Before (Verbose):                                    │
│ "You are a product matching assistant. Your task     │
│  is to identify which candidate item (if any)        │
│  refers to the same real-world product as the        │
│  given query item. Each item name is a short         │
│  retail description that may include brand,          │
│  product type, weight, size, quantity, or            │
│  packaging information..."                           │
│                                                       │
│ Tokens: ~150                                         │
└──────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────┐
│ After (Optimized):                                   │
│ "Match query to candidates. Return index (1-5)       │
│  or -1 if no match. Consider brand, type, size."     │
│                                                       │
│ Tokens: ~25                                          │
│                                                       │
│ Savings: 83% reduction in prompt tokens              │
└──────────────────────────────────────────────────────┘

Expected Savings: 10-20%


Combined Cost Analysis
──────────────────────

Current Monthly Cost (estimate):
• 10,000 queries/month
• 3 models per query (ensemble)
• ~$0.005 per query
• Total: $150/month

After Optimization:
• Smart routing:     -50% → $75
• Caching:          -25% → $56
• Batch processing: -15% → $48
• Prompt opt:       -15% → $41

Final Cost: $41/month
Total Savings: 73% ($109/month)
```

---

**Document Version:** 1.0  
**Last Updated:** January 12, 2026  
**Maintained By:** AI Gateway Architecture Team
