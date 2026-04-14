# 📋 Client Briefing Questions - AI Gateway Implementation

**Date:** January 12, 2026  
**Purpose:** Architecture Briefing & Requirements Gathering  
**Project:** CP-Axtra Item Mapping - AI Gateway Design & Setup

---

## 🎯 CRITICAL QUESTIONS (Must Ask)

### 1. Current Architecture & Infrastructure

**Q1.1: Databricks Environment**
- Which Databricks workspace(s) are you using? (Dev/Staging/Prod)
- What is the workspace URL?
- What tier/edition? (Standard, Premium, Enterprise)
- Current compute configuration? (cluster types, autoscaling settings)
- Do you have Unity Catalog enabled?

**Q1.2: Current FMAPI Gateway Usage**
- Who manages the FMAPI Gateway (`api.cpaxtra.info`)?
- Are there usage quotas or rate limits currently?
- What is the current monthly spend on LLM API calls?
- Do you have access to FMAPI logs/metrics?
- Are there other teams using the same gateway?

**Q1.3: Data Storage**
- Where are the source tables stored? (catalog.schema.table structure)
- Current data volume? (# of Makro items, # of Lotus items, # of competitor items)
- How often is data refreshed?
- Are embeddings pre-computed and stored, or generated on-demand?
- Table access permissions - who has read/write access?

---

## 🔐 SECURITY & COMPLIANCE

### 2. Security Requirements

**Q2.1: API Key Management**
- How are API keys currently managed? (We saw hardcoded keys ⚠️)
- Do you have existing Databricks Secret scopes?
- Who should have access to manage secrets?
- Is there a key rotation policy?

**Q2.2: Data Privacy (CRITICAL for Thailand)**
- What PII data types are in your product descriptions?
  - Customer names/IDs?
  - Phone numbers?
  - Email addresses?
  - Location data?
- Have you conducted a PDPA (Personal Data Protection Act) assessment?
- Are there restrictions on sending data to external LLM providers?
- Do you need on-premise/Thai-hosted LLM options?

**Q2.3: Access Control**
- Who should have access to the AI Gateway?
- Are there different permission levels needed (read-only, execute, admin)?
- Should usage be tracked per user/team?
- Any department-level budget allocation needed?

---

## 💰 COST & BUDGET

### 3. Cost Management

**Q3.1: Current Spending**
- What is your current monthly LLM API cost?
- What was spent on the MVP2 development?
- Do you have cost breakdown by model? (GPT-4o vs Llama vs Gemini)
- Any unexpected cost spikes?

**Q3.2: Budget & Limits**
- What is the approved budget for this project?
- Do you need daily/weekly/monthly spending limits?
- Who should receive cost alerts?
- At what threshold should alerts trigger? (e.g., 80% of budget)

**Q3.3: Cost Attribution**
- Do you need to track costs by:
  - User/team?
  - Project/use case?
  - Product category (fresh food, dry goods, etc.)?
  - Entity (Makro vs Lotus)?

---

## 🎯 USE CASES & REQUIREMENTS

### 4. Product Matching Use Case

**Q4.1: Current Performance**
- What is the current match accuracy? (We saw 78-80% in docs)
- How many items are you matching? (weekly/monthly volume)
- What is acceptable latency per match?
- Any false positive/negative examples we should review?

**Q4.2: Categories & Expansion**
- Currently optimized for "Fresh Food" - what other categories?
  - Dry goods?
  - Beverages?
  - Non-food?
  - Electronics?
- Different matching rules per category?
- Priority order for category expansion?

**Q4.3: Match Quality Requirements**
- What match confidence threshold is acceptable?
- How do you handle ambiguous matches?
- Is human-in-the-loop validation needed?
- How often do you re-validate matches?

### 5. Other Use Cases (Beyond Product Matching)

**Q5.1: Existing Use Cases**
- Are there other LLM use cases besides product matching?
- Planned use cases in next 6-12 months?
- Should the AI Gateway support multiple use cases?

**Q5.2: Future Requirements**
- Customer service chatbots?
- Price analysis/commentary?
- Product description generation?
- Market intelligence/competitor analysis?

---

## 🏗️ TECHNICAL DETAILS

### 6. Model & Embeddings

**Q6.1: Embedding Model**
- Why was `multilingual-e5-small` (384 dim) chosen?
- Have you tested other embedding models?
- Are Thai-specific models (e.g., Typhoon) needed?
- Is the embedding model performance satisfactory?

**Q6.2: Reranker Model**
- Performance of `BAAI/bge-reranker-v2-m3`?
- Have you benchmarked alternatives?
- Any issues with Thai language reranking?

**Q6.3: LLM Selection**
- Why these 3 models: GPT-4o, Llama-3.3-70B, Gemini-2.5-flash?
- Have you tested GPT-4o-mini for cost savings?
- Interest in Thai-language models (Typhoon, SeaLLM)?
- Acceptable to use external APIs, or need self-hosted?

### 7. Vector Search & Scalability

**Q7.1: Current FAISS Usage**
- How many vectors currently in FAISS index?
- Any performance issues or crashes?
- How long to rebuild index?
- Is it acceptable to migrate to Databricks Vector Search?

**Q7.2: Scalability Requirements**
- Expected growth: # of items in next 12 months?
- Peak query load? (queries per minute/hour)
- Need for real-time updates to vector index?
- Cross-entity search requirements? (search across Makro + Lotus + competitors simultaneously)

### 8. MLflow & Experiment Tracking

**Q8.1: Current Practices**
- How do you currently track model experiments?
- Version control for code? (Git, Databricks Repos?)
- How do you compare model performance across runs?
- Any existing MLflow usage?

**Q8.2: Requirements**
- Need to track all pipeline stages, or just LLM calls?
- Should experiments be shared across team?
- Automatic vs manual experiment logging?

---

## 🛡️ GUARDRAILS & MONITORING

### 9. Guardrails Requirements

**Q9.1: PII Protection**
- What specific PII patterns need masking?
  - Thai ID cards (13 digits)
  - Thai phone numbers (08x, 09x, 06x)
  - Email addresses
  - Physical addresses
  - Others?
- Can you provide sample data with PII for testing?

**Q9.2: Content Filtering**
- Any prohibited content that should be filtered?
- Prompt injection attempts - how to handle? (block, log, alert)
- Should there be maximum input/output token limits?

**Q9.3: Rate Limiting**
- What rate limits are appropriate?
  - Per user?
  - Per team/project?
  - Per endpoint?
- How to handle rate limit violations?

### 10. Monitoring & Alerting

**Q10.1: Monitoring Requirements**
- What metrics are most important to track?
  - Cost per query?
  - Latency percentiles?
  - Match accuracy over time?
  - Token usage?
  - Error rates?

**Q10.2: Alerting**
- Who should receive alerts?
- What conditions should trigger alerts?
  - Cost threshold exceeded
  - Error rate spike
  - Latency degradation
  - Guardrail violations
- Preferred alerting mechanism? (Email, Slack, PagerDuty, Databricks)

**Q10.3: Dashboard Access**
- Who needs access to monitoring dashboard?
- Real-time vs daily/weekly reports?
- Any specific KPIs required for management reporting?

---

## 👥 TEAM & OPERATIONS

### 11. Team Structure

**Q11.1: Current Team**
- Who are the primary users of this system?
- Team size and roles?
- Geographic distribution (Bangkok, other locations)?
- Working hours/timezone considerations?

**Q11.2: Responsibilities**
- Who will administer the AI Gateway?
- Who handles incidents/issues?
- On-call rotation needed?
- Escalation path?

### 12. Support & Maintenance

**Q12.1: Support Requirements**
- Expected support level (24/7, business hours)?
- Response time SLA for incidents?
- Who provides support (internal team, external vendor)?

**Q12.2: Knowledge Transfer**
- Who needs training?
- Preferred training format (hands-on, documentation, video)?
- Timeline for knowledge transfer sessions?

---

## 🚀 IMPLEMENTATION & TIMELINE

### 13. Environment & Deployment

**Q13.1: Development Environment**
- Do you have a Dev/Staging environment?
- Can we deploy AI Gateway to Dev first?
- Testing process before production?
- Rollback strategy if issues?

**Q13.2: Deployment Permissions**
- Who has deployment permissions?
- Change management process?
- Maintenance windows available?

### 14. Timeline & Priorities

**Q14.1: Urgency**
- What is the target go-live date?
- Are there any hard deadlines? (business milestones, competitive pressures)
- What is the critical path?

**Q14.2: Priorities**
- Most urgent: Security fixes, cost optimization, or scalability?
- Can we phase the rollout? (e.g., AI Gateway first, then Vector Search)
- Any features that can be deferred?

---

## 📊 SUCCESS CRITERIA

### 15. Acceptance Criteria

**Q15.1: Technical Success**
- What metrics define success?
  - Uptime % (we proposed 99.5%)
  - Cost reduction target (we estimated 50-70%)
  - Performance (latency, accuracy)
- How will you measure success?

**Q15.2: Business Success**
- What business outcomes are expected?
  - Reduction in manual mapping effort?
  - Faster time-to-market for new products?
  - Improved pricing decisions?
- How do you quantify ROI?

---

## 🔍 DISCOVERY QUESTIONS

### 16. Pain Points & Challenges

**Q16.1: Current Pain Points**
- What are the biggest challenges with the current system?
- What takes the most time?
- What causes the most frustration?
- Any recent incidents or issues?

**Q16.2: Previous Attempts**
- Have you tried other solutions before?
- What worked/didn't work?
- Lessons learned?

### 17. Integration & Dependencies

**Q17.1: Downstream Systems**
- What systems consume the matching results?
  - Dashboards?
  - Pricing systems?
  - Inventory management?
- APIs or batch export?

**Q17.2: Upstream Dependencies**
- Where does source data come from?
- Data quality issues?
- Update frequency?
- Data validation process?

---

## 🎯 STRATEGIC QUESTIONS

### 18. Long-Term Vision

**Q18.1: 6-12 Month Roadmap**
- What are the next features/improvements?
- Other analytics initiatives?
- Plans for AI/ML adoption across the organization?

**Q18.2: Scalability & Growth**
- Expected business growth?
- New markets/entities to include?
- International expansion?

---

## 📝 DOCUMENTATION & SAMPLES

### 19. Documentation Requests

**Q19.1: Existing Documentation**
- Do you have architecture diagrams?
- API documentation for downstream systems?
- Data dictionaries for tables?
- Previous design decisions documented?

**Q19.2: Sample Data (Request for Testing)**
- Can we get sample data for testing? (anonymized)
  - 100-500 product pairs
  - Mix of matched and non-matched
  - Different categories
  - Edge cases (ambiguous matches, wrong matches)
- Gold-labeled validation dataset?

---

## ✅ ACTION ITEMS TO TRACK

### 20. Follow-up Items

**Q20.1: Information Needed**
- [ ] Databricks workspace URL and access
- [ ] Current FMAPI gateway credentials (to be moved to secrets)
- [ ] Monthly cost data (last 3-6 months)
- [ ] Table names and schema documentation
- [ ] Sample datasets for testing
- [ ] Existing monitoring/logging setup

**Q20.2: Decisions Needed**
- [ ] Approval for AI Gateway architecture
- [ ] Budget confirmation
- [ ] Timeline and milestones
- [ ] Priority order for features
- [ ] Security/compliance sign-off

**Q20.3: Access Needed**
- [ ] Databricks workspace (Admin or Contributor)
- [ ] Git/version control access
- [ ] FMAPI gateway access
- [ ] Monitoring tools access
- [ ] Documentation repository

---

## 🎤 MEETING TIPS

### How to Structure the Briefing

1. **Start with Context (5 min)**
   - Thank them for the .dbc file and documentation
   - Confirm you've analyzed the code and understand the MVP2 implementation
   - Outline the agenda

2. **Current State Validation (15 min)**
   - Walk through your understanding of their architecture
   - Ask clarifying questions (Sections 1, 6, 7)
   - Identify any gaps in your understanding

3. **Critical Issues Discussion (15 min)**
   - Security concerns (hardcoded keys)
   - Scalability limitations (FAISS)
   - Cost optimization opportunities
   - Get their perspective on priorities

4. **Requirements Gathering (30 min)**
   - Go through Sections 2-5, 9-10
   - Focus on must-haves vs nice-to-haves
   - Understand constraints and dependencies

5. **Implementation Planning (20 min)**
   - Present the 10-week roadmap
   - Discuss timeline and milestones
   - Identify resources and access needed

6. **Next Steps (5 min)**
   - Agree on follow-up actions
   - Schedule next meetings
   - Define communication channels

---

## 📋 CHECKLIST FOR MEETING

**Before the Meeting:**
- [ ] Review all extracted code files
- [ ] Review their model report document
- [ ] Prepare architecture diagrams to show
- [ ] Have this question list ready
- [ ] Set up screen sharing
- [ ] Test demo environment (if showing anything)

**During the Meeting:**
- [ ] Take detailed notes
- [ ] Record meeting (with permission)
- [ ] Ask for clarification if unclear
- [ ] Confirm action items and owners
- [ ] Get contact info for follow-ups

**After the Meeting:**
- [ ] Send meeting summary within 24 hours
- [ ] Update documentation based on answers
- [ ] Create updated project plan
- [ ] Schedule follow-up sessions

---

## 🎯 EXPECTED OUTCOMES

By end of this briefing, you should have:

1. ✅ **Validated** your understanding of current architecture
2. ✅ **Identified** critical security and compliance requirements
3. ✅ **Confirmed** budget and cost constraints
4. ✅ **Clarified** technical requirements (scalability, performance)
5. ✅ **Established** success criteria and priorities
6. ✅ **Agreed** on next steps and timeline
7. ✅ **Obtained** necessary access and sample data

---

## 📞 KEY CONTACTS TO IDENTIFY

During the meeting, identify:

- **Technical Lead:** Architecture decisions, technical reviews
- **Business Owner:** Budget approval, business requirements
- **Product Owner:** Feature prioritization, acceptance criteria
- **Data Engineer:** Table access, data pipeline support
- **Security/Compliance:** Guardrails, PII requirements
- **Operations:** Monitoring, incident response

---

**Good luck with your briefing! 🚀**

Focus on questions in Sections 1-5 and 9-10 as highest priority if time is limited.

---

**Document:** Client Briefing Questions  
**Version:** 1.0  
**Date:** January 12, 2026
