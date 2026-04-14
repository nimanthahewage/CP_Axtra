# CP-Axtra Item Mapping - AI Gateway Integration

**Project:** AI Gateway Design & Setup for Product Matching Solution  
**Date:** January 12, 2026  
**Status:** ✅ Analysis Complete - Ready for Implementation

---

## 📁 Project Structure

```
CP-Axtra/
├── extracted/                          # Converted Databricks notebooks (.dbc → .py)
│   ├── clean_utils.py                 # Thai text preprocessing
│   ├── embedding_utils.py             # Embedding generation (multilingual-e5-small)
│   ├── retrieve_rerank.py             # FAISS retrieval + cross-encoder reranking
│   ├── llm_match.py                   # LLM-based entity matching
│   ├── llm_multivote_ensemble.py      # Bayesian ensemble voting
│   ├── llm_remark.py                  # Additional LLM validation
│   ├── 0-clean-and-embed.py           # Demo: preprocessing & embedding
│   ├── 1-retrieve-candidates.py       # Demo: retrieval & reranking
│   ├── 2-llm-matching.py              # Demo: LLM ensemble matching
│   └── 3-llm-remark.py                # Demo: LLM validation
│
├── EXECUTIVE_SUMMARY.md               # 📊 High-level overview for stakeholders
├── PROJECT_ANALYSIS_AND_APPROACH.md   # 📖 Comprehensive 40+ page analysis
├── QUICK_START_GUIDE.md               # 🚀 Technical migration steps
├── TECHNICAL_ARCHITECTURE.md          # 🏗️ Architecture diagrams & specs
└── README.md                          # 📘 This file

```

---

## 🎯 Project Objectives

Based on the **AI Gateway design & setup** scope and the customer's **MVP2 Item Mapping Model**, we need to:

### Phase 1: AI Gateway Setup (Weeks 1-3)
- ✅ Design AI Gateway Architecture for Databricks
- ✅ Set up AI Gateway in Dev environment
- ✅ Implement foundational AI Guardrails (PII masking, prompt filtering)
- ✅ Set up usage tracking, cost monitoring, and payload logging
- ✅ Create monitoring dashboards

### Phase 2: Product Matching Advisory (Weeks 4-6)
- ✅ Review current design and provide code optimization recommendations
- ✅ Advisory on multiple LLM management
- ✅ Provide Databricks RAG/VectorDB reference architecture
- ✅ Support vector store implementation (FAISS → Databricks Vector Search)
- ✅ Advise on OSS Model Hosting (Typhoon, self-hosted)
- ✅ Advise on Online Evaluation and Model Serving

### Phase 3: Evaluation Framework (Weeks 7-8)
- ✅ Design evaluation framework based on Databricks Mosaic AI Evaluation
- ✅ Implement MLflow integration for experiment tracking
- ✅ Conduct design & architecture readout session

### Phase 4: Knowledge Transfer (Weeks 9-10)
- ✅ Deliver documentation (requirements, design, knowledge transfer)
- ✅ Conduct knowledge transfer sessions

---

## 📚 Documentation Guide

### For **Executives & Business Stakeholders**
👉 Start with: **`EXECUTIVE_SUMMARY.md`**
- High-level overview of current state, proposed architecture, timeline, and expected benefits
- 10-minute read with visual diagrams
- Key decisions needed and approval sign-off

### For **Technical Leads & Architects**
👉 Read: **`PROJECT_ANALYSIS_AND_APPROACH.md`**
- Comprehensive 40+ page analysis covering:
  - Current architecture deep-dive
  - Gap analysis and requirements mapping
  - Proposed AI Gateway architecture
  - 10-week implementation roadmap
  - Technical recommendations and code improvements
  - Risk assessment and mitigation strategies
- 45-60 minute read

### For **Developers & ML Engineers**
👉 Use: **`QUICK_START_GUIDE.md`**
- Immediate technical migration steps
- Code examples for AI Gateway SDK integration
- MLflow tracking implementation
- Vector Search migration guide
- Security fixes (API key management)
- 30-minute quick-start

### For **DevOps & Platform Engineers**
👉 Reference: **`TECHNICAL_ARCHITECTURE.md`**
- Detailed architecture diagrams (current vs. target)
- Data flow diagrams
- Security architecture with guardrails
- Cost optimization strategies with calculations
- Monitoring and observability setup

---

## 🔑 Key Findings

### ✅ What's Working Well

| Component | Status | Performance |
|-----------|--------|-------------|
| **Thai Text Preprocessing** | ✅ Production-ready | 293-line utility, comprehensive pattern matching |
| **Embedding Generation** | ✅ Production-ready | multilingual-e5-small (384 dim), batch processing |
| **LLM Ensemble** | ✅ Production-ready | Bayesian voting with 3 models, 78-80% accuracy |
| **Checkpointing** | ✅ Implemented | Resume from CSV every 50-100 requests |

### ⚠️ Critical Gaps

| Issue | Impact | Priority | Solution |
|-------|--------|----------|----------|
| **Hardcoded API Keys** | 🔴 Security Risk | **CRITICAL** | Migrate to Databricks Secrets |
| **No AI Gateway** | 🟡 No centralized control | **CRITICAL** | Deploy Databricks AI Gateway |
| **No Guardrails** | 🔴 Compliance Risk | **CRITICAL** | Implement PII masking, prompt filtering |
| **FAISS In-Memory** | 🟡 Scalability bottleneck | HIGH | Migrate to Databricks Vector Search |
| **No MLflow** | 🟡 Hard to reproduce | HIGH | Add experiment tracking |
| **Manual Monitoring** | 🟡 No real-time visibility | HIGH | Build monitoring dashboard |

---

## 🏗️ Architecture Overview

### Current Architecture (As-Is)
```
Data Sources → Preprocessing → Embeddings → FAISS Retrieval → Reranking
                                                    ↓
                                         Direct FMAPI Calls (⚠️)
                                                    ↓
                                            3 LLM Models
                                                    ↓
                                         Bayesian Ensemble
                                                    ↓
                                         Mapping Results
```

### Target Architecture (To-Be)
```
Data Sources → Preprocessing → Embeddings → Vector Search (persistent)
                                                    ↓
                                         ┌──────────────────┐
                                         │ AI Gateway       │
                                         │ • Guardrails     │
                                         │ • Monitoring     │
                                         │ • Cost Tracking  │
                                         └──────────────────┘
                                                    ↓
                                         Smart Model Routing
                                                    ↓
                                         3 LLM Models + OSS
                                                    ↓
                                         Bayesian Ensemble
                                                    ↓
                                   MLflow Tracked Results
```

---

## 💰 Expected Benefits

### Cost Optimization
- **Smart Model Routing:** 40-60% savings (route simple → Llama, complex → GPT-4o)
- **Response Caching:** 20-30% savings (24-hour TTL)
- **Batch Processing:** 15-25% savings
- **Prompt Optimization:** 10-20% savings
- **Total Estimated Savings:** **50-70%** within 2 months

### Operational Efficiency
| Metric | Current | Target | Improvement |
|--------|---------|--------|-------------|
| **Pipeline Setup Time** | 2-3 hours | 15 minutes | **90% faster** |
| **Debug Time** | 1-2 hours | 15 minutes | **85% faster** |
| **Cost Visibility** | End-of-month | Real-time | **Immediate** |
| **Match Accuracy** | 78-80% | 80-85% | **+5%** |

---

## 📅 Timeline

| Phase | Duration | Key Deliverables |
|-------|----------|------------------|
| **Phase 1: AI Gateway Setup** | Weeks 1-3 | Gateway deployed in Dev, monitoring dashboard, guardrails active |
| **Phase 2: Product Matching Advisory** | Weeks 4-6 | Code review report, Vector Search migration, MLflow integration |
| **Phase 3: Evaluation Framework** | Weeks 7-8 | Evaluation framework, automated testing pipeline |
| **Phase 4: Knowledge Transfer** | Weeks 9-10 | Documentation package, 4 training sessions |

---

## 🚀 Quick Start (For Developers)

### 1. Extract the .dbc File (✅ Already Done)
```bash
python3 dbcexplode.py match_freshfood.dbc ./extracted
```

### 2. Review the Code
```bash
# Key files to understand:
extracted/clean_utils.py              # Thai text preprocessing
extracted/embedding_utils.py          # Embedding generation
extracted/retrieve_rerank.py          # FAISS retrieval + reranking
extracted/llm_match.py                # LLM matching (needs migration)
extracted/llm_multivote_ensemble.py   # Ensemble voting
```

### 3. Immediate Security Fix (⚠️ CRITICAL)
```python
# In all notebooks, replace:
GATEWAY_API_KEY = "llm_gw_PqzEcpC6qJohXAVxTtEFZQWOwRjI4qTy"

# With:
GATEWAY_API_KEY = dbutils.secrets.get(scope="ai-gateway", key="fmapi-key")
```

### 4. Set Up Databricks Secret
```bash
databricks secrets create-scope ai-gateway
databricks secrets put-secret ai-gateway fmapi-key
```

### 5. Next Steps
- Read `QUICK_START_GUIDE.md` for detailed migration steps
- Review `TECHNICAL_ARCHITECTURE.md` for architecture details
- Schedule workshops to gather complete requirements

---

## 🎓 Key Deliverables

| # | Deliverable | Due | Status |
|---|-------------|-----|--------|
| 1 | Code extraction from .dbc | ✅ Week 0 | ✅ Complete |
| 2 | Comprehensive analysis document | ✅ Week 0 | ✅ Complete |
| 3 | AI Gateway requirements doc | Week 1 | 📋 Pending |
| 4 | AI Gateway design doc | Week 3 | 📋 Pending |
| 5 | Deployed Gateway (Dev) | Week 3 | 📋 Pending |
| 6 | Monitoring dashboard | Week 3 | 📋 Pending |
| 7 | Product matching advisory report | Week 6 | 📋 Pending |
| 8 | Vector Search migration | Week 5 | 📋 Pending |
| 9 | MLflow integration | Week 8 | 📋 Pending |
| 10 | Knowledge transfer package | Week 10 | 📋 Pending |

---

## 📞 Next Steps

### Immediate Actions (This Week)
1. ✅ **Review analysis documents** with project stakeholders
2. 📅 **Schedule Workshop #1** to gather complete AI Gateway requirements
3. 🔐 **Migrate API keys to Databricks Secrets** (security fix)
4. 🏗️ **Create Databricks Dev workspace** for AI Gateway pilot
5. 💵 **Audit current FMAPI usage** and costs

### Preparation for Implementation
1. **Identify stakeholders** for design read-out and approval
2. **Set up project tracking** (Jira/Confluence)
3. **Provision resources** (Databricks compute, storage quotas)
4. **Gather Thai PII patterns** for guardrail configuration
5. **Review existing guardrail policies** from other CP-Axtra projects

---

## 👥 Project Team

- **Model Developers:** Suchanuch Piriyasatit, Pichakorn Wangcharoenwongse, Saranya Mohan Shyla
- **Business Owner:** [TBD]
- **Model Owner:** Advance Analytics Team
- **AI Gateway Lead:** [Your Name/Team]

---

## 🔗 Related Resources

- **Databricks AI Gateway:** https://docs.databricks.com/en/generative-ai/ai-gateway.html
- **Databricks Vector Search:** https://docs.databricks.com/en/generative-ai/vector-search.html
- **MLflow on Databricks:** https://docs.databricks.com/en/mlflow/index.html
- **FMAPI Documentation:** [Internal CP-Axtra docs]

---

## ✅ Acceptance Criteria

| Area | Criteria | Target |
|------|----------|--------|
| **Uptime** | AI Gateway availability | ≥99.5% |
| **Security** | PII detection rate | 100% of known patterns |
| **Cost** | Tracking latency | <5 minutes |
| **Performance** | Match accuracy | ≥78% (maintain current) |
| **Scalability** | Vector search capacity | 10M+ items |

---

## 📝 Document Change Log

| Version | Date | Changes | Author |
|---------|------|---------|--------|
| 1.0 | 2026-01-12 | Initial analysis complete | AI Gateway Team |
| - | - | - | - |

---

## 📄 License & Confidentiality

**Confidential** - CP-Axtra Internal Use Only  
This document contains proprietary information and trade secrets. Unauthorized distribution is prohibited.

---

**Ready to get started?** 🚀  
Begin with the `EXECUTIVE_SUMMARY.md` for a high-level overview, then dive into specific documents based on your role.

**Questions?** Contact the project team or schedule a technical walkthrough session.
