# 🎯 AI Gateway Requirements Workshop - Product Matching Use Case

**Date:** January 14, 2026  
**Duration:** 2-3 hours  
**Attendees:** Product Team, Data Science, Platform Engineering, Architecture  
**Objective:** Gather detailed requirements for AI Gateway setup (4-week project)

---

## 📋 Workshop Agenda

### Session 1: Current State Analysis (45 mins)
- Review existing product matching solution
- Understand current FMAPI usage and costs
- Identify pain points and limitations

### Session 2: AI Gateway Requirements (60 mins)
- Define route requirements
- Determine guardrail needs
- Specify monitoring and alerting requirements

### Session 3: Prioritization & Sign-off (30 mins)
- Prioritize features for 4-week scope
- Define success criteria
- Obtain initial alignment

---

## 📊 SECTION 1: Current State Analysis

### 1.1 Current Infrastructure

**Q1.1:** How are you currently calling LLMs for product matching?
- [ ] Direct API calls to OpenAI, Together, Google
- [ ] Through FMAPI Gateway (https://api.cpaxtra.info/v1/standard/inference)
- [ ] Mix of both
- [ ] Other: _______________

**Q1.2:** Where is your API key currently stored?
- [ ] Hardcoded in notebooks (SECURITY RISK)
- [ ] Databricks Secrets
- [ ] Environment variables
- [ ] Other: _______________

**Current State:** _Your code shows hardcoded key in `2-llm-matching.py` line 29_

**Q1.3:** Which LLM providers are you currently using?
- [ ] OpenAI (GPT-4o)
- [ ] Together AI (Llama-3.3-70B)
- [ ] Google (Gemini-2.5-flash)
- [ ] FMAPI Gateway
- [ ] Other: _______________

**Q1.4:** How do you currently handle LLM failures?
- [ ] Manual retry
- [ ] Automatic retry with exponential backoff
- [ ] Switch to different model
- [ ] Fail and continue with next item
- [ ] Other: _______________

---

### 1.2 Current Costs & Usage

**Q1.5:** What is your current monthly LLM spend?
- Total monthly cost: $____________
- Breakdown by provider:
  - OpenAI: $____________
  - Together AI: $____________
  - Google: $____________
  - FMAPI: $____________

**Q1.6:** How many items do you process per batch run?
- Fresh food category: ____________ items
- Other categories (if any): ____________ items
- Total per month: ____________ items

**Q1.7:** How often do you run product matching?
- [ ] Daily
- [ ] Weekly
- [ ] Monthly
- [ ] Ad-hoc
- [ ] Other: _______________

**Q1.8:** What is your current match success rate?
- Fresh food: ______% (you mentioned 78-80%)
- Other categories: ______%

**Q1.9:** How long does a typical batch run take?
- Fresh food (10,000 items): ______ hours
- Acceptable maximum duration: ______ hours

---

### 1.3 Current Pain Points

**Q1.10:** What are the biggest challenges with your current setup?
(Rate 1-5, where 5 = critical issue)

| Challenge | Rating | Details |
|-----------|--------|---------|
| API key security (hardcoded) | ___/5 | |
| Cost visibility | ___/5 | |
| Error handling | ___/5 | |
| Performance/speed | ___/5 | |
| Monitoring/observability | ___/5 | |
| Scalability (FAISS in-memory) | ___/5 | |
| Manual intervention required | ___/5 | |
| Other: _____________ | ___/5 | |

**Q1.11:** Have you experienced any of these issues?
- [ ] LLM API rate limits hit
- [ ] Unexpected high costs
- [ ] Long processing times (>4 hours)
- [ ] Memory errors (FAISS index too large)
- [ ] API key exposure/rotation challenges
- [ ] Difficulty tracking costs per category
- [ ] Other: _______________

---

## 🛡️ SECTION 2: Guardrails Requirements

### 2.1 Input Validation

**Q2.1:** What is the typical length of your product matching prompts?
- Minimum: ______ characters
- Maximum: ______ characters
- Average: ______ characters

**Q2.2:** Should we enforce a maximum prompt length?
- [ ] Yes, hard limit at: ______ characters
- [ ] Yes, soft limit with warning at: ______ characters
- [ ] No, allow any length

**Q2.3:** Do your product descriptions ever contain sensitive information?
- [ ] Customer names
- [ ] Phone numbers
- [ ] Email addresses
- [ ] Thai national ID numbers
- [ ] Credit card information
- [ ] None of the above
- [ ] Other: _______________

**Action:** If YES to any above, we need PII detection guardrails.

**Q2.4:** Are your product names coming from a controlled database?
- [ ] Yes, from internal catalog (low injection risk)
- [ ] No, from external sources (need validation)
- [ ] Mix of both

**Q2.5:** Should we block processing if invalid input is detected?
- [ ] Yes, fail immediately
- [ ] No, log warning and continue
- [ ] Depends on violation type

---

### 2.2 Output Validation

**Q2.6:** What format do you expect from LLM responses?
- [ ] JSON with match_index and reasoning
- [ ] List of indices [1, 2, 5]
- [ ] Plain text response
- [ ] Other: _______________

**Example from your code:**
```json
{
  "match_index": 2,
  "reasoning": "Both products are 'นมสดโอเมก้า3 รสจืด' from Foremost"
}
```

**Q2.7:** Should we validate that LLM returns expected format?
- [ ] Yes, fail if format is wrong
- [ ] Yes, retry with different model
- [ ] No, handle in application code

**Q2.8:** What should happen if LLM returns "no match"?
- [ ] Accept as valid result
- [ ] Retry with different model
- [ ] Flag for manual review
- [ ] Other: _______________

---

### 2.3 Rate Limiting

**Q2.9:** What rate limits do you need for batch processing?
- Requests per minute per endpoint: ______
- Concurrent requests: ______
- Daily request limit: ______

**Note:** Your current code processes sequentially with 100-item checkpoints.

**Q2.10:** Should rate limits be per:
- [ ] Per endpoint (GPT-4o, Llama, Gemini separate)
- [ ] Per job (all models combined)
- [ ] Per category (fresh food, beverages, etc.)
- [ ] Other: _______________

**Q2.11:** What should happen if rate limit is hit?
- [ ] Queue requests and retry after cooldown
- [ ] Fail immediately with error
- [ ] Switch to alternative model
- [ ] Other: _______________

---

### 2.4 Cost Controls

**Q2.12:** Should we implement cost limits?
- [ ] Yes, per batch job: $______
- [ ] Yes, per day: $______
- [ ] Yes, per month: $______
- [ ] No, just track costs

**Q2.13:** What should happen if cost limit is exceeded?
- [ ] Stop processing immediately
- [ ] Continue but send alert
- [ ] Switch to cheaper model (Gemini)
- [ ] Other: _______________

**Q2.14:** Who should receive cost alerts?
- Name: _______________
- Email: _______________
- Slack channel: _______________

---

## 📊 SECTION 3: Monitoring Requirements

### 3.1 Metrics to Track

**Q3.1:** Which metrics are most important for your team?
(Rank 1-10, where 10 = most critical)

| Metric | Priority | Details/Notes |
|--------|----------|---------------|
| Total cost per batch | ___/10 | |
| Cost per item | ___/10 | |
| Cost by model (GPT vs Llama vs Gemini) | ___/10 | |
| Processing duration | ___/10 | |
| Match success rate | ___/10 | |
| Error rate | ___/10 | |
| Token usage (prompt + completion) | ___/10 | |
| Average latency per request | ___/10 | |
| Model accuracy comparison | ___/10 | |
| Other: _____________ | ___/10 | |

**Q3.2:** What granularity do you need for cost tracking?
- [ ] Per batch job (recommended for batch processing)
- [ ] Per category (fresh food, beverages, etc.)
- [ ] Per model (GPT-4o, Llama, Gemini)
- [ ] Per item (too granular, not recommended)
- [ ] Other: _______________

**Q3.3:** How often should monitoring data be refreshed?
- [ ] Real-time (sub-minute) - NOT NEEDED for batch
- [ ] Every 15 minutes
- [ ] Hourly
- [ ] Daily (recommended for batch)
- [ ] Weekly
- [ ] Other: _______________

---

### 3.2 Dashboard Requirements

**Q3.4:** Who needs access to the monitoring dashboard?
- [ ] Data Scientists
- [ ] Product Team
- [ ] Finance/FinOps
- [ ] Platform Engineering
- [ ] Management/Leadership
- [ ] Other: _______________

**Q3.5:** What should the main dashboard show?
(Select all that apply)

- [ ] Daily cost trend (last 30 days)
- [ ] Cost breakdown by model
- [ ] Cost per item trend
- [ ] Match success rate over time
- [ ] Processing duration per batch
- [ ] Error and retry counts
- [ ] Token usage (prompt vs completion)
- [ ] Model performance comparison
- [ ] Monthly cost projection
- [ ] Other: _______________

**Q3.6:** Do you need drill-down capabilities?
- [ ] Yes, from daily summary to individual batch details
- [ ] Yes, from total cost to per-model cost
- [ ] Yes, from success rate to failed items
- [ ] No, summary level is sufficient

---

### 3.3 Alerting Requirements

**Q3.7:** What conditions should trigger alerts?
(Select all that apply)

| Alert Condition | Priority | Threshold | Action |
|-----------------|----------|-----------|--------|
| Daily cost exceeds $X | [ ] Critical [ ] Warning | $______ | |
| Error rate exceeds X% | [ ] Critical [ ] Warning | ______% | |
| Batch duration exceeds X hours | [ ] Critical [ ] Warning | ______ hrs | |
| Match rate drops below X% | [ ] Critical [ ] Warning | ______% | |
| API key expires in X days | [ ] Critical [ ] Warning | ______ days | |
| Model endpoint unavailable | [ ] Critical [ ] Warning | N/A | |
| Other: _____________ | [ ] Critical [ ] Warning | ______ | |

**Q3.8:** How should alerts be delivered?
- [ ] Email to: _______________
- [ ] Slack channel: _______________
- [ ] PagerDuty
- [ ] Databricks notification
- [ ] Other: _______________

**Q3.9:** What hours should alerts be active?
- [ ] 24/7
- [ ] Business hours only (9am-6pm Bangkok time)
- [ ] During batch processing window only
- [ ] Other: _______________

---

### 3.4 Logging Requirements

**Q3.10:** Should we log full request/response payloads?
- [ ] Yes, for all requests (NOT RECOMMENDED - too much data)
- [ ] Yes, but only for failed requests
- [ ] Yes, but only sample (e.g., 1% of requests)
- [ ] No, just log summaries per batch

**Note:** For 10,000 items x 3 models = 30,000 requests per batch. Full logging = expensive storage.

**Q3.11:** How long should logs be retained?
- Batch summary logs: ______ days
- Error logs: ______ days
- Performance metrics: ______ days
- Cost data: ______ days (recommend 365+ for trend analysis)

**Q3.12:** Do you need audit trail for:
- [ ] Who ran which batch job
- [ ] When API keys were rotated
- [ ] Configuration changes to AI Gateway
- [ ] Model version changes
- [ ] Other: _______________

---

## 🔐 SECTION 4: Security & Access Control

### 4.1 API Key Management

**Q4.1:** Who should have access to manage API keys?
- [ ] Data Scientists (read-only)
- [ ] Platform Engineering (read/write)
- [ ] Security Team (read/write)
- [ ] Other: _______________

**Q4.2:** How often should API keys be rotated?
- [ ] Every 30 days
- [ ] Every 90 days
- [ ] Every 180 days
- [ ] Manually when needed
- [ ] Other: _______________

**Q4.3:** Do you have a process for emergency key rotation?
- [ ] Yes, documented procedure
- [ ] No, need to establish
- [ ] Not sure

**Q4.4:** Which secret scope should we use?
- [ ] Create new: `product-matching-secrets` (recommended)
- [ ] Use existing: _______________
- [ ] Not sure, recommend best practice

---

### 4.2 Access Control

**Q4.5:** Who should be able to call AI Gateway endpoints?
- [ ] All data scientists
- [ ] Specific service principal for scheduled jobs
- [ ] Specific users: _______________
- [ ] Anyone in Databricks workspace
- [ ] Other: _______________

**Q4.6:** Do you need different access levels for:
- [ ] Dev environment (less restrictive)
- [ ] Prod environment (more restrictive)
- [ ] Not applicable (Dev only for now)

**Q4.7:** Should we implement IP allowlisting?
- [ ] Yes, from Databricks cluster IPs only
- [ ] Yes, from specific IPs: _______________
- [ ] No, authentication is sufficient
- [ ] Not sure

---

### 4.3 Compliance & Governance

**Q4.8:** Are there any compliance requirements we should know about?
- [ ] PDPA (Personal Data Protection Act - Thailand)
- [ ] Data residency requirements
- [ ] Data retention policies
- [ ] Audit requirements
- [ ] None that we're aware of
- [ ] Other: _______________

**Q4.9:** Do product descriptions contain personal data?
- [ ] Yes, frequently
- [ ] Yes, occasionally
- [ ] No, only product information
- [ ] Not sure

**Q4.10:** Should we implement data masking for logs?
- [ ] Yes, mask all product names in logs
- [ ] Yes, mask only if PII detected
- [ ] No, product names are public info
- [ ] Other: _______________

---

## 🏗️ SECTION 5: Architecture Preferences

### 5.1 Model Routing

**Q5.1:** How should we route requests to models?
- [ ] Sequential (current approach): GPT-4o → Llama → Gemini
- [ ] Parallel (all 3 models simultaneously, then ensemble)
- [ ] Smart routing (start with cheapest, escalate if needed)
- [ ] Primary/fallback (try GPT-4o, fallback to Llama if error)
- [ ] Other: _______________

**Current approach:** Your code runs all 3 models, then uses Bayesian ensemble voting.

**Q5.2:** Should we implement model fallback for errors?
- [ ] Yes, if GPT-4o fails, try Llama, then Gemini
- [ ] No, retry same model 3 times
- [ ] Depends on error type
- [ ] Other: _______________

**Q5.3:** Should we cache LLM responses?
- [ ] Yes, if same product pair appears again, use cached result
- [ ] No, always call LLM fresh
- [ ] Only for evaluation/testing
- [ ] Other: _______________

**Estimated cache hit rate:** If you process same categories weekly, could save 20-30% cost.

---

### 5.2 Integration with Existing Code

**Q5.4:** How should AI Gateway integrate with your current notebooks?
- [ ] Drop-in replacement (minimal code changes)
- [ ] New utility functions (moderate changes)
- [ ] Complete refactor (major changes)
- [ ] Other: _______________

**Q5.5:** Should we preserve your current checkpoint/resume mechanism?
- [ ] Yes, keep CSV checkpoints (simple, works well)
- [ ] Migrate to Delta table checkpoints (more robust)
- [ ] Both (CSV for compatibility, Delta for new code)
- [ ] Other: _______________

**Current mechanism:** Your code saves to CSV every 100 items, supports `resume=True`.

**Q5.6:** Do you want to keep your Bayesian ensemble voting logic?
- [ ] Yes, it's working well (78-80% accuracy)
- [ ] Yes, but improve sensitivity/specificity parameters
- [ ] No, explore simpler majority voting
- [ ] Other: _______________

---

### 5.3 Scalability Planning

**Q5.7:** What is your expected growth in next 12 months?
- Items per batch: ______ → ______ (current → future)
- Categories to add: _______________
- Batch frequency: ______ → ______ per week

**Q5.8:** When will you hit FAISS scalability limit?
- Current FAISS index size: ~______ million vectors
- Expected in 6 months: ~______ million vectors
- FAISS in-memory limit: ~1-2 million vectors (depends on RAM)

**Q5.9:** Should we plan FAISS → Vector Search migration?
- [ ] Yes, include in this 4-week project
- [ ] Yes, but as follow-up project (weeks 5-8)
- [ ] No, FAISS is sufficient for now
- [ ] Not sure, need consultation

**Recommendation:** If you'll exceed 1M vectors in next 6 months, plan migration now.

---

## 🎯 SECTION 6: Success Criteria

### 6.1 Functional Requirements

**Q6.1:** What must work for you to consider this project successful?
(Check all that are MUST-HAVE)

- [ ] API keys stored in Databricks Secrets (not hardcoded)
- [ ] 3 model endpoints accessible through AI Gateway
- [ ] Basic input validation (length, format)
- [ ] Cost tracking per batch job
- [ ] Dashboard showing daily costs
- [ ] Integration with existing notebooks (minimal code changes)
- [ ] Can process 10,000 items in <2 hours
- [ ] Error rate <5%
- [ ] Other: _______________

**Q6.2:** What are nice-to-have features (not critical for MVP)?
- [ ] Advanced PII detection
- [ ] Model response caching
- [ ] Automated model fallback
- [ ] Real-time cost alerts
- [ ] Detailed per-item logs
- [ ] Other: _______________

---

### 6.2 Performance Requirements

**Q6.3:** What is acceptable performance for batch processing?
- Maximum duration for 10,000 items: ______ hours
- Maximum acceptable error rate: ______%
- Minimum match success rate: ______%

**Q6.4:** Should AI Gateway add latency overhead?
- [ ] <100ms per request is acceptable
- [ ] <500ms per request is acceptable
- [ ] <1 second per request is acceptable
- [ ] Any overhead is fine (batch processing, not latency-sensitive)

---

### 6.3 Cost Requirements

**Q6.5:** What is your target for cost optimization?
- [ ] Reduce cost by 10-20%
- [ ] Reduce cost by 30-50%
- [ ] Just track costs better (no reduction target)
- [ ] Other: _______________

**Q6.6:** What is acceptable monthly budget?
- Dev environment: $______ per month
- Production (future): $______ per month

**Q6.7:** Should we optimize for:
- [ ] Lowest cost (use cheaper models more)
- [ ] Highest accuracy (use best models regardless of cost)
- [ ] Balance of cost and accuracy
- [ ] Other: _______________

---

### 6.4 Delivery Requirements

**Q6.8:** What documentation do you need?
- [ ] Architecture design document
- [ ] API usage guide for data scientists
- [ ] Operational runbook
- [ ] Troubleshooting guide
- [ ] Cost optimization recommendations
- [ ] Other: _______________

**Q6.9:** How many knowledge transfer sessions do you need?
- [ ] 1 session (2 hours): Overview for all stakeholders
- [ ] 2 sessions: Tech deep-dive + operational training
- [ ] 3 sessions: Architecture + hands-on + troubleshooting
- [ ] 4+ sessions: _______________

**Q6.10:** Who needs to attend knowledge transfer?
- [ ] Data Science team
- [ ] Platform Engineering
- [ ] Product team
- [ ] Finance/FinOps
- [ ] Management
- [ ] Other: _______________

---

## 🚀 SECTION 7: Timeline & Priorities

### 7.1 Timeline Constraints

**Q7.1:** Are there any hard deadlines?
- Project completion: _______________
- Budget approval deadline: _______________
- Production deployment target: _______________

**Q7.2:** Is the 4-week timeline acceptable?
- [ ] Yes, 4 weeks is fine
- [ ] No, need faster: ______ weeks
- [ ] No, can be slower: ______ weeks

**Q7.3:** Can you dedicate resources for:
- Requirements workshop: ______ hours
- Design review: ______ hours
- Integration testing: ______ days
- Knowledge transfer: ______ sessions

---

### 7.2 Priority Ranking

**Q7.4:** Rank these deliverables by priority (1 = highest):

| Deliverable | Priority | Must-Have or Nice-to-Have |
|-------------|----------|---------------------------|
| Secret management (API keys) | _____ | [ ] Must [ ] Nice |
| AI Gateway routes (3 models) | _____ | [ ] Must [ ] Nice |
| Basic guardrails | _____ | [ ] Must [ ] Nice |
| Cost monitoring dashboard | _____ | [ ] Must [ ] Nice |
| Batch job logging | _____ | [ ] Must [ ] Nice |
| Error alerting | _____ | [ ] Must [ ] Nice |
| Integration with existing code | _____ | [ ] Must [ ] Nice |
| Documentation | _____ | [ ] Must [ ] Nice |
| Knowledge transfer | _____ | [ ] Must [ ] Nice |

**Q7.5:** If we can only deliver 70% of planned features in 4 weeks, which should we cut?
1. _______________
2. _______________
3. _______________

---

## 📝 SECTION 8: Open Questions & Risks

### 8.1 Technical Risks

**Q8.1:** Are there any technical constraints we should know about?
- [ ] Databricks workspace restrictions
- [ ] Network connectivity limitations
- [ ] Budget constraints
- [ ] Resource availability (engineers)
- [ ] Other: _______________

**Q8.2:** Do you have Databricks Unity Catalog enabled?
- [ ] Yes, fully enabled
- [ ] Partially enabled
- [ ] No, not yet
- [ ] Not sure

**Note:** Unity Catalog is required for some AI Gateway features.

**Q8.3:** What is your current Databricks Runtime version?
- Runtime: _______________
- Python version: _______________

**Q8.4:** Are there any dependencies on other projects?
- [ ] FAISS → Vector Search migration
- [ ] Data quality improvements
- [ ] Catalog expansion
- [ ] Other: _______________

---

### 8.2 Organizational Risks

**Q8.5:** Who are the key stakeholders for sign-off?
- Technical approval: _______________
- Budget approval: _______________
- Security approval: _______________

**Q8.6:** Are there any conflicting priorities?
- [ ] Other projects competing for same resources
- [ ] Budget freeze
- [ ] Organizational changes
- [ ] None that we know of

**Q8.7:** What is the escalation path if issues arise?
- Level 1 (day-to-day): _______________
- Level 2 (blockers): _______________
- Level 3 (critical): _______________

---

## ✅ Workshop Deliverables & Next Steps

### Immediate Actions (End of Workshop):
1. **Prioritized requirements list** (must-have vs nice-to-have)
2. **Risk mitigation plan** for top 3 risks
3. **Timeline agreement** (4 weeks or adjusted)
4. **Sign-off on scope** (what's in, what's out)

### Follow-up Actions (Within 48 hours):
1. **Detailed architecture design** based on requirements
2. **Cost estimate** for Dev environment
3. **Resource allocation** (who works on what)
4. **Design review scheduling** (Week 1, Day 5)

### Documentation to Produce:
1. **Requirements Document** (1-2 days after workshop)
2. **Architecture Design** (by end of Week 1)
3. **Implementation Plan** (detailed Week 2-4 breakdown)

---

## 📞 Contact Information

**Workshop Facilitator:** _______________  
**Product Owner:** _______________  
**Technical Lead:** _______________  
**Architecture Lead:** _______________

---

## 📎 Appendix: Pre-Workshop Preparation

### For Data Science Team:
- [ ] Review existing code in `extracted/` folder
- [ ] Gather cost data (last 3 months)
- [ ] Document current pain points
- [ ] Prepare use case examples

### For Platform Engineering:
- [ ] Check Databricks workspace configuration
- [ ] Verify Unity Catalog status
- [ ] Review current secret management approach
- [ ] Check available monitoring tools

### For Product Team:
- [ ] Define success metrics
- [ ] Clarify budget constraints
- [ ] Identify stakeholders for sign-off
- [ ] Prepare prioritization criteria

---

**Version:** 1.0  
**Last Updated:** January 14, 2026  
**Status:** Ready for Workshop  
**Estimated Duration:** 2-3 hours
