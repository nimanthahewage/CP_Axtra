# CP-Axtra Item Mapping Project - Analysis & AI Gateway Integration Approach

**Date:** January 12, 2026  
**Project:** Item Mapping MVP2 - AI Gateway Design & Setup  
**Scope:** Product Matching between Makro, Lotus's, and Competitors

---

## 1. EXECUTIVE SUMMARY

### Current State
The customer has developed an **MVP2 Item Mapping Model** that combines:
- **Embedding-based retrieval** (multilingual-e5-small)
- **Cross-encoder reranking** (BAAI/bge-reranker-v2-m3)
- **Multi-LLM ensemble** (GPT-4o, Llama-3.3-70B, Gemini-2.5-flash)

The system is built on **Databricks** and uses the FMAPI Gateway for LLM calls.

### Scope Requirement
Based on the project scope documents, we need to:
1. **Design AI Gateway Architecture** for Databricks integration
2. **Set up foundational AI Guardrails** (PII masking, prompt filtering)
3. **Implement usage tracking, cost monitoring, and payload logging**
4. **Create monitoring dashboards**
5. **Conduct knowledge transfer**
6. **Provide advisory on MLflow, RAG/VectorDB, and OSS model hosting**

---

## 2. CURRENT ARCHITECTURE ANALYSIS

### 2.1 Existing Components

```
┌─────────────────────────────────────────────────────────────────┐
│                    CURRENT ARCHITECTURE                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  [Data Sources]                                                  │
│   └─ makro.f_daily_competitor_item_location                     │
│   └─ makro.ma_product_master                                    │
│                                                                  │
│  [Stage 1: Data Preprocessing]                                  │
│   └─ clean_utils.py                                             │
│      • Remove units, sizes, pack indicators                     │
│      • Remove sale/promotion words                              │
│      • Normalize Thai text                                      │
│                                                                  │
│  [Stage 2: Embedding Generation]                                │
│   └─ embedding_utils.py                                         │
│      • Model: intfloat/multilingual-e5-small (384 dim)          │
│      • Batch processing with sentence-transformers              │
│      • Stored in: dev.t4_aa_items_mapping.stg_item_map_embeddings│
│                                                                  │
│  [Stage 3: Retrieval & Reranking]                              │
│   └─ retrieve_rerank.py                                         │
│      • FAISS IndexFlatIP (inner product/cosine similarity)      │
│      • Retrieve top-k (15-20 candidates)                        │
│      • Rerank with BAAI/bge-reranker-v2-m3                      │
│      • Output top-5 candidates                                  │
│                                                                  │
│  [Stage 4: LLM Matching]                                        │
│   └─ llm_match.py                                               │
│      • API: https://api.cpaxtra.info/v1/standard/inference      │
│      • Models: GPT-4o, Llama-3.3-70B, Gemini-2.5-flash         │
│      • Checkpointing every 50-100 requests                      │
│                                                                  │
│  [Stage 5: Ensemble Decisioning]                               │
│   └─ llm_multivote_ensemble.py                                  │
│      • Bayesian voting with model-specific sensitivity/specificity│
│      • Prior: P(match) = 0.15-0.20                              │
│      • Outputs: has_match decision + selected competitor item   │
│                                                                  │
│  [Output]                                                        │
│   └─ Validated product mapping table                            │
└─────────────────────────────────────────────────────────────────┘
```

### 2.2 Code Structure Analysis

#### **Core Modules:**

| Module | Purpose | Key Functions | Dependencies |
|--------|---------|---------------|--------------|
| `clean_utils.py` | Text preprocessing for Thai product names | `clean_name_udf()` | Regex patterns for units, sizes, promotions |
| `embedding_utils.py` | Generate semantic embeddings | `embed_passage()` | sentence-transformers, multilingual-e5-small |
| `retrieve_rerank.py` | Fast candidate retrieval + precision reranking | `create_faiss_index()`, `retrieve_then_rerank()` | FAISS, CrossEncoder |
| `llm_match.py` | LLM-based entity matching with checkpointing | `run_llm_matching()`, `run_multiple_llms()` | Requests, FMAPI Gateway |
| `llm_multivote_ensemble.py` | Bayesian ensemble of multiple LLMs | `ensemble_llms_binary()`, `combine_model_results_for_ensemble()` | PySpark |
| `llm_remark.py` | Additional LLM validation/commentary | (Similar to llm_match) | FMAPI Gateway |

#### **Example Workflows:**

| Notebook | Purpose |
|----------|---------|
| `0-clean-and-embed.py` | Demo: Clean Thai text → Generate embeddings |
| `1-retrieve-candidates.py` | Demo: FAISS search → Rerank → Get top 10 candidates |
| `2-llm-matching.py` | Demo: Run single/multiple LLMs → Ensemble voting |
| `3-llm-remark.py` | Demo: Additional LLM-based validation |

---

## 3. AI GATEWAY REQUIREMENTS MAPPING

### 3.1 Key Activities from Scope Document

| Activity | Current State | Gap Analysis | Priority |
|----------|---------------|--------------|----------|
| **Gather requirements via workshops** | ✅ Product matching use case documented | Need to document other use cases | HIGH |
| **Design AI Gateway Architecture** | ⚠️ Using FMAPI endpoint directly | No dedicated gateway architecture | **CRITICAL** |
| **Map Databricks AI Gateway services** | ❌ Not implemented | Need FMAPI → Databricks Gateway mapping | **CRITICAL** |
| **Conduct design read-out session** | ❌ Not done | Required for approval | HIGH |
| **Set up AI gateway in Dev environment** | ⚠️ Using production FMAPI | Need isolated Dev gateway | HIGH |
| **Set up foundational AI Guardrails** | ❌ No guardrails implemented | PII masking, prompt filtering needed | **CRITICAL** |
| **Set up usage tracking & cost monitoring** | ⚠️ Basic cost tracking in code | No centralized monitoring | **CRITICAL** |
| **Set up foundational AI gateway dashboard** | ❌ Not implemented | Need real-time monitoring | HIGH |
| **Conduct Knowledge transfer** | ❌ Not done | Documentation + training needed | MEDIUM |

### 3.2 Product Matching Advisory Requirements

| Activity | Current State | Gap Analysis | Priority |
|----------|---------------|--------------|----------|
| **Review current design & code** | ✅ Code extracted and analyzed | This document | HIGH |
| **Walkthrough on multiple LLM management** | ✅ Implemented in `llm_match.py` | Need optimization advisory | MEDIUM |
| **Advisory on OSS Model Hosting** | ❌ Using external APIs | Typhoon/OSS hosting strategy needed | MEDIUM |
| **Review MLflow implementation** | ❌ No MLflow integration | Need experiment tracking | HIGH |
| **Databricks RAG/VectorDB reference architecture** | ⚠️ Using FAISS locally | Need Databricks Vector Search | **CRITICAL** |
| **Support vector store implementation** | ⚠️ FAISS in-memory | Migration to persistent vector DB | HIGH |
| **Advise on Online Eval** | ❌ No online evaluation | A/B testing framework needed | MEDIUM |
| **Advise on Databricks Model Serving** | ❌ Not using Model Serving | Real-time inference endpoint needed | HIGH |

---

## 4. PROPOSED AI GATEWAY ARCHITECTURE

### 4.1 Target Architecture

```
┌────────────────────────────────────────────────────────────────────┐
│                  PROPOSED AI GATEWAY ARCHITECTURE                   │
├────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │                    APPLICATION LAYER                         │  │
│  │  • Databricks Notebooks                                      │  │
│  │  • ML Pipelines                                              │  │
│  │  • Dashboard Applications                                    │  │
│  └──────────────────────┬──────────────────────────────────────┘  │
│                         │                                          │
│  ┌──────────────────────▼──────────────────────────────────────┐  │
│  │              DATABRICKS AI GATEWAY                           │  │
│  │  ┌────────────────────────────────────────────────────────┐ │  │
│  │  │  Request Router & Load Balancer                        │ │  │
│  │  └────────────────────────────────────────────────────────┘ │  │
│  │  ┌────────────────────────────────────────────────────────┐ │  │
│  │  │  AI GUARDRAILS LAYER                                   │ │  │
│  │  │  • PII Detection & Masking (Thai language support)     │ │  │
│  │  │  • Prompt Injection Detection                          │ │  │
│  │  │  • Content Filtering                                   │ │  │
│  │  │  • Rate Limiting per user/endpoint                     │ │  │
│  │  └────────────────────────────────────────────────────────┘ │  │
│  │  ┌────────────────────────────────────────────────────────┐ │  │
│  │  │  OBSERVABILITY & MONITORING                            │ │  │
│  │  │  • Request/Response Logging                            │ │  │
│  │  │  • Token Usage Tracking                                │ │  │
│  │  │  • Latency Monitoring                                  │ │  │
│  │  │  • Cost Attribution (per project/user)                 │ │  │
│  │  └────────────────────────────────────────────────────────┘ │  │
│  │  ┌────────────────────────────────────────────────────────┐ │  │
│  │  │  CREDENTIAL MANAGEMENT                                 │ │  │
│  │  │  • Secure API Key Storage (Databricks Secrets)         │ │  │
│  │  │  • Dynamic Credential Rotation                         │ │  │
│  │  └────────────────────────────────────────────────────────┘ │  │
│  └──────────────────────┬──────────────────────────────────────┘  │
│                         │                                          │
│  ┌──────────────────────▼──────────────────────────────────────┐  │
│  │              MODEL ENDPOINTS LAYER                           │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐  │  │
│  │  │  FMAPI       │  │  Databricks  │  │  OSS Models      │  │  │
│  │  │  External    │  │  Foundation  │  │  (Self-hosted)   │  │  │
│  │  │  Models      │  │  Model API   │  │  • Typhoon       │  │  │
│  │  │  • GPT-4o    │  │              │  │  • Local LLMs    │  │  │
│  │  │  • Gemini    │  │              │  │                  │  │  │
│  │  │  • Llama     │  │              │  │                  │  │  │
│  │  └──────────────┘  └──────────────┘  └──────────────────┘  │  │
│  └─────────────────────────────────────────────────────────────┘  │
│                                                                     │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │              VECTOR DATABASE LAYER                           │  │
│  │  • Databricks Vector Search (managed)                        │  │
│  │  • Delta Lake with Vector Index                              │  │
│  │  • Automatic sync with source tables                         │  │
│  └─────────────────────────────────────────────────────────────┘  │
│                                                                     │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │              MLFLOW INTEGRATION                              │  │
│  │  • Experiment Tracking (retrieval metrics, LLM performance)  │  │
│  │  • Model Registry (versioned embeddings & rerankers)         │  │
│  │  • Feature Store (preprocessed product attributes)           │  │
│  └─────────────────────────────────────────────────────────────┘  │
│                                                                     │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │              MONITORING DASHBOARDS                           │  │
│  │  • Real-time cost per endpoint                               │  │
│  │  • Token usage trends                                        │  │
│  │  • User activity tracking                                    │  │
│  │  • Model performance comparison                              │  │
│  │  • Guardrail trigger alerts                                  │  │
│  └─────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────┘
```

### 4.2 AI Gateway Services Mapping

| Databricks Service | Current Implementation | Recommended Migration | Benefit |
|--------------------|------------------------|----------------------|---------|
| **AI Gateway Routes** | Direct FMAPI calls in `llm_match.py` | Databricks Gateway with route configs | Centralized management, failover |
| **Secrets Management** | Hardcoded API key in notebooks | Databricks Secrets (`dbutils.secrets.get()`) | Security, rotation |
| **Vector Search** | FAISS in-memory indexes | Databricks Vector Search (Delta Sync) | Persistent, scalable, auto-sync |
| **Model Serving** | External API calls | Databricks Model Serving endpoints | Low-latency, versioned deployments |
| **MLflow Tracking** | Manual cost logging | MLflow experiments with auto-logging | Reproducibility, comparison |
| **Feature Store** | Ad-hoc preprocessing | Databricks Feature Store | Consistent features, lineage |

---

## 5. IMPLEMENTATION ROADMAP

### Phase 1: AI Gateway Setup (Weeks 1-3)

#### Week 1: Requirements & Design
- [ ] **Workshop 1:** Gather complete requirements for all use cases beyond product matching
- [ ] **Design AI Gateway Architecture** specific to Databricks environment
- [ ] Map existing FMAPI endpoints to Databricks AI Gateway routes
- [ ] Define guardrail policies (PII patterns for Thai language, prompt injection rules)
- [ ] Design monitoring schema (cost tracking, latency, user activity)

#### Week 2: Dev Environment Setup
- [ ] **Set up Databricks AI Gateway in Dev workspace**
  - Configure routes for GPT-4o, Llama-3.3-70B, Gemini-2.5-flash
  - Set up secrets management for API keys
  - Implement rate limiting (per user, per endpoint)
- [ ] **Implement AI Guardrails:**
  - PII masking for Thai text (phone numbers, IDs)
  - Basic prompt filtering (injection attempts)
  - Input/output token limits
- [ ] **Set up observability:**
  - Request/response logging to Delta tables
  - Token usage tracking with cost calculation
  - Latency metrics collection

#### Week 3: Integration & Testing
- [ ] **Migrate product matching code to use AI Gateway:**
  - Update `llm_match.py` to use Databricks Gateway SDK
  - Replace hardcoded API keys with secrets
  - Test checkpoint resume functionality
- [ ] **Create monitoring dashboard:**
  - Cost per endpoint (daily/weekly/monthly)
  - Token usage by user and project
  - Latency percentiles (p50, p95, p99)
  - Guardrail trigger alerts
- [ ] **Conduct design read-out session** with stakeholders for approval

---

### Phase 2: Product Matching Advisory (Weeks 4-6)

#### Week 4: Technical Walkthrough & Code Review
- [ ] **Session 1: Current Architecture Walkthrough**
  - Review retrieval pipeline (`clean_utils.py`, `embedding_utils.py`, `retrieve_rerank.py`)
  - Discuss FAISS index strategy and scaling limitations
  - Review checkpointing mechanism
  
- [ ] **Session 2: Multiple LLM Management Advisory**
  - Review `llm_match.py` and `llm_multivote_ensemble.py`
  - Discuss optimal model selection strategies
  - Recommend fallback/retry logic
  - Advisory on cost optimization (model routing based on complexity)

- [ ] **Session 3: OSS Model Hosting Strategy**
  - Evaluate Typhoon vs. other Thai language models
  - Recommend hosting on Databricks Model Serving vs. external
  - Cost-benefit analysis: OSS vs. commercial APIs

#### Week 5: Databricks RAG/VectorDB Migration
- [ ] **Provide Databricks Vector Search reference architecture**
  - Delta Live Tables for automatic embeddings generation
  - Vector Search index configuration (dimensions, similarity metric)
  - Query optimization patterns
  
- [ ] **Support implementation of persistent vector store:**
  - Migrate FAISS indexes to Databricks Vector Search
  - Set up Delta Sync for automatic index updates
  - Benchmark query performance (FAISS vs. Vector Search)
  
- [ ] **MLflow integration for retrieval experiments:**
  - Track embedding model versions
  - Log retrieval metrics (recall@k, precision@k)
  - Compare reranker models (BGE vs. alternatives)

#### Week 6: Advanced Features & Optimization
- [ ] **Advise on Online Evaluation Framework:**
  - A/B testing setup for LLM ensemble vs. single models
  - Human-in-the-loop validation workflow
  - Champion/challenger model strategy
  
- [ ] **Advise on Databricks Model Serving for real-time inference:**
  - Deploy embedding model as serverless endpoint
  - Deploy reranker as GPU-accelerated endpoint
  - Set up LLM routing logic (based on request characteristics)
  
- [ ] **Conduct optimization readout sessions:**
  - Cost optimization recommendations
  - Latency optimization strategies
  - Scaling considerations for production

---

### Phase 3: Evaluation Framework (Weeks 7-8)

#### Week 7: Evaluation Design
- [ ] **Gather requirements on required metrics** (precision, recall, F1, cost per match)
- [ ] **Identify requirements for MLflow integration:**
  - Experiment tracking schema
  - Model registry structure
  - Automated evaluation triggers
  
- [ ] **Design evaluation framework based on Databricks Mosaic AI Evaluation:**
  - Online evaluation (real-time A/B testing)
  - Offline evaluation with gold-labeled datasets
  - Experimentation setup for hyperparameter tuning

#### Week 8: Implementation & Readout
- [ ] **Implement MLflow tracking for all pipeline stages:**
  - Preprocessing metrics
  - Embedding quality metrics
  - Retrieval performance (recall@k)
  - Reranker accuracy
  - LLM ensemble performance (sensitivity, specificity, accuracy)
  
- [ ] **Set up automated evaluation pipelines:**
  - Daily batch evaluation on validation set
  - Alert on performance degradation
  
- [ ] **Conduct design & architecture readout session**
- [ ] **Deliver LLM Evaluation framework documentation**

---

### Phase 4: Knowledge Transfer & Documentation (Weeks 9-10)

#### Week 9: Documentation
- [ ] **AI Gateway Requirements Document:**
  - Architecture diagrams
  - Route configurations
  - Guardrail policies
  - Monitoring setup
  
- [ ] **AI Gateway Design Document:**
  - Technical specifications
  - API reference
  - Security considerations
  - Failover strategies
  
- [ ] **Knowledge Transfer Document:**
  - Setup guides
  - Operational runbooks
  - Troubleshooting guides
  - Best practices

#### Week 10: Knowledge Transfer Sessions
- [ ] **Session 1: AI Gateway Administration**
  - Managing routes and endpoints
  - Monitoring dashboards
  - Incident response
  
- [ ] **Session 2: Product Matching Pipeline Operations**
  - Running end-to-end matching workflow
  - Checkpoint management and recovery
  - Model performance evaluation
  
- [ ] **Session 3: MLflow & Experiment Management**
  - Tracking experiments
  - Comparing model versions
  - Deploying to production
  
- [ ] **Session 4: Vector Search & RAG Best Practices**
  - Managing vector indexes
  - Optimizing retrieval queries
  - Scaling considerations

---

## 6. TECHNICAL RECOMMENDATIONS

### 6.1 Immediate Code Improvements

#### 1. **Migrate to Databricks AI Gateway SDK**

**Current Code (`llm_match.py`):**
```python
headers = {
    "X-API-Key": api_key,
    "Content-Type": "application/json",
}
response = requests.post(api_url, json=payload, headers=headers, timeout=request_timeout)
```

**Recommended:**
```python
from databricks.ai_gateway import AIGatewayClient

client = AIGatewayClient(
    route_name="product-matching-gpt4o",
    workspace_url=spark.conf.get("spark.databricks.workspaceUrl")
)

response = client.predict(
    messages=[{"role": "user", "content": prompt}],
    temperature=0.0,
    max_tokens=300
)
```

#### 2. **Replace Hardcoded API Keys with Secrets**

**Current Code:**
```python
GATEWAY_API_KEY = "llm_gw_PqzEcpC6qJohXAVxTtEFZQWOwRjI4qTy"  # ⚠️ SECURITY RISK
```

**Recommended:**
```python
api_key = dbutils.secrets.get(scope="ai-gateway", key="fmapi-key")
```

#### 3. **Migrate FAISS to Databricks Vector Search**

**Current Code (`retrieve_rerank.py`):**
```python
import faiss
index = faiss.IndexFlatIP(d)  # In-memory, not persistent
index.add(embs)
D, I = index.search(q_emb, search_k)
```

**Recommended:**
```python
from databricks.vector_search.client import VectorSearchClient

vsc = VectorSearchClient()
index = vsc.get_index(
    endpoint_name="product-matching-endpoint",
    index_name="catalog.schema.item_embeddings_index"
)

results = index.similarity_search(
    query_vector=q_emb,
    columns=["item_id", "product_name", "embedding"],
    num_results=search_k
)
```

#### 4. **Add MLflow Experiment Tracking**

**Recommended Addition:**
```python
import mlflow

with mlflow.start_run(run_name="product-matching-ensemble"):
    mlflow.log_params({
        "embedding_model": "multilingual-e5-small",
        "reranker_model": "bge-reranker-v2-m3",
        "search_k": 15,
        "rerank_k": 5,
        "llm_models": ["gpt4o", "llama70b", "gemini25"],
        "prior_match": 0.20
    })
    
    # Run matching pipeline
    df_result = run_multiple_llms(...)
    
    # Log metrics
    mlflow.log_metrics({
        "total_queries": total_queries,
        "matched_items": matched_count,
        "match_rate": match_rate,
        "total_cost_usd": total_cost,
        "avg_latency_ms": avg_latency
    })
    
    # Log artifacts
    mlflow.log_artifact("results.csv")
```

### 6.2 Guardrails Implementation

#### **PII Masking for Thai Language**

```python
import re

THAI_PHONE_PATTERN = r'0[689]\d{8}'
THAI_ID_PATTERN = r'\d{13}'

def mask_pii_thai(text: str) -> str:
    """Mask PII in Thai text before sending to LLM"""
    text = re.sub(THAI_PHONE_PATTERN, '[PHONE]', text)
    text = re.sub(THAI_ID_PATTERN, '[ID]', text)
    return text
```

#### **Prompt Injection Detection**

```python
INJECTION_PATTERNS = [
    r'ignore previous instructions',
    r'disregard all prior',
    r'forget everything',
    r'system:\s*you are now',
]

def detect_injection(prompt: str) -> bool:
    """Detect potential prompt injection attempts"""
    prompt_lower = prompt.lower()
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, prompt_lower):
            return True
    return False
```

### 6.3 Cost Optimization Strategies

| Strategy | Current | Recommended | Expected Savings |
|----------|---------|-------------|------------------|
| **Model Routing** | Always use GPT-4o | Route simple queries to Llama-3.3, complex to GPT-4o | 40-60% |
| **Caching** | No caching | Cache embeddings + LLM responses for identical queries | 20-30% |
| **Batch Processing** | Sequential API calls | Batch API requests where possible | 15-25% |
| **Prompt Optimization** | Verbose prompts | Compress prompts, use few-shot examples | 10-20% |
| **Ensemble Optimization** | 3 models always | Dynamic ensemble (1-3 models based on confidence) | 30-50% |

---

## 7. RISKS & MITIGATION

| Risk | Impact | Probability | Mitigation |
|------|--------|-------------|------------|
| **API Rate Limiting** | Pipeline failures | Medium | Implement exponential backoff, use multiple endpoints |
| **Cost Overruns** | Budget exceeded | High | Set daily spending limits, alerts at 80% threshold |
| **Data Privacy** | PII exposure to external LLMs | Medium | Implement guardrails, use on-prem models for sensitive data |
| **Model Drift** | Accuracy degradation | Medium | Continuous evaluation, automated retraining triggers |
| **Vendor Lock-in** | Dependent on specific APIs | High | Abstract LLM interface, maintain OSS fallback options |
| **Thai Language Support** | Embedding/LLM quality issues | Low | Benchmark Thai-specific models (Typhoon), validate on Thai dataset |
| **Scalability** | FAISS in-memory limits | High | Migrate to Databricks Vector Search (persistent, scalable) |

---

## 8. SUCCESS CRITERIA

### 8.1 AI Gateway Setup
- [ ] AI Gateway deployed in Dev environment with ≥99.5% uptime
- [ ] All API calls routed through gateway (0% direct FMAPI calls)
- [ ] Guardrails blocking 100% of detected PII/injection attempts
- [ ] Cost tracking dashboard showing per-endpoint costs with <5min latency
- [ ] Knowledge transfer completed with 100% team certification

### 8.2 Product Matching Optimization
- [ ] Vector Search migration completed with ≤10% latency increase
- [ ] MLflow tracking integrated for all experiments
- [ ] Match accuracy maintained or improved (≥78% precision)
- [ ] Cost reduced by ≥30% through optimization strategies
- [ ] Online evaluation framework deployed with A/B testing capability

### 8.3 Documentation & Knowledge Transfer
- [ ] AI Gateway requirements document approved by stakeholders
- [ ] AI Gateway design document completed with architecture diagrams
- [ ] Operational runbooks created for all critical workflows
- [ ] Knowledge transfer sessions completed with ≥90% satisfaction rating

---

## 9. NEXT STEPS

### Immediate Actions (This Week):
1. **Schedule Workshop #1** to gather complete AI Gateway requirements
2. **Audit current FMAPI usage** and identify all endpoints
3. **Create Databricks Dev workspace** for AI Gateway pilot
4. **Review existing guardrail policies** from other CP-Axtra projects
5. **Set up initial monitoring tables** in Delta Lake

### Preparation for Phase 1:
1. **Prepare architecture diagrams** for design read-out session
2. **Identify stakeholders** for approval process
3. **Gather Thai PII patterns** for guardrail configuration
4. **Set up project tracking** (Jira/Confluence)
5. **Provision necessary resources** (compute, storage quotas)

---

## 10. CONTACT & ESCALATION

**Project Team:**
- **Model Developers:** Suchanuch Piriyasatit, Pichakorn Wangcharoenwongse, Saranya Mohan Shyla
- **Business Owner:** TBD
- **Model Owner:** Advance Analytics Team
- **AI Gateway Lead:** [Your Name/Team]

**Escalation Path:**
1. Technical Issues → Model Developers
2. Architecture Decisions → AI Gateway Lead
3. Business Alignment → Business Owner
4. Resource/Budget → Model Owner (AA Team)

---

## APPENDIX A: Code Inventory

### Extracted Files Summary:

| File | Lines | Purpose | Dependencies | Status |
|------|-------|---------|--------------|--------|
| `clean_utils.py` | 293 | Thai text preprocessing | regex, PySpark | ✅ Production-ready |
| `embedding_utils.py` | 35 | Embedding generation | sentence-transformers | ✅ Production-ready |
| `retrieve_rerank.py` | 351 | FAISS retrieval + reranking | FAISS, CrossEncoder | ⚠️ Needs Vector Search migration |
| `llm_match.py` | 926 | LLM matching with checkpointing | Requests, FMAPI | ⚠️ Needs Gateway SDK migration |
| `llm_multivote_ensemble.py` | 350 | Bayesian ensemble voting | PySpark | ✅ Production-ready |
| `llm_remark.py` | [TBD] | LLM validation/commentary | FMAPI | ⚠️ Needs review |
| `0-clean-and-embed.py` | 104 | Demo notebook: preprocessing → embedding | All above | ✅ Demo |
| `1-retrieve-candidates.py` | [TBD] | Demo notebook: FAISS search → rerank | retrieve_rerank.py | ✅ Demo |
| `2-llm-matching.py` | 154 | Demo notebook: LLM ensemble | llm_match.py, ensemble | ✅ Demo |
| `3-llm-remark.py` | [TBD] | Demo notebook: LLM validation | llm_remark.py | ✅ Demo |

---

## APPENDIX B: References

1. **Databricks AI Gateway Documentation:** https://docs.databricks.com/en/generative-ai/ai-gateway.html
2. **Databricks Vector Search:** https://docs.databricks.com/en/generative-ai/vector-search.html
3. **MLflow on Databricks:** https://docs.databricks.com/en/mlflow/index.html
4. **Databricks Model Serving:** https://docs.databricks.com/en/machine-learning/model-serving/index.html
5. **FMAPI Documentation:** [Internal CP-Axtra docs]
6. **Thai Language Models (Typhoon):** https://opentyphoon.ai/

---

**Document Version:** 1.0  
**Last Updated:** January 12, 2026  
**Next Review:** Week 3 (after Dev Gateway setup)
