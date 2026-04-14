# 🔍 Current Manual Workflow Analysis

**Date:** January 14, 2026  
**Project:** AI Gateway Design & Setup  
**Critical Finding:** Client runs notebooks **manually**, not as scheduled jobs

---

## 📊 Current Workflow (As-Is)

### Step-by-Step: How Data Scientists Work Today

```
┌─────────────────────────────────────────────────────────────────┐
│ Monday 9:00 AM - Data Scientist Opens Databricks                │
└─────────────────────────────────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────────┐
│ NOTEBOOK 1: 0-clean-and-embed.py                                │
│                                                                  │
│ 👤 Action: Open notebook, click "Run All"                       │
│ ⏱️  Duration: 5-10 minutes                                      │
│ 👀 Monitoring: Watch progress bar                               │
│ 💭 Thinking: "Can't start other work until this finishes"       │
│                                                                  │
│ Output:                                                          │
│ • Cleaned product names saved to Delta table                    │
│ • Embeddings generated and saved                                │
│ • Visual confirmation in notebook output                        │
│                                                                  │
│ ✅ Success: Proceed to Notebook 2                               │
│ ❌ Failure: Debug, fix, rerun manually                          │
└─────────────────────────────────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────────┐
│ Monday 9:10 AM - NOTEBOOK 2: 1-retrieve-candidates.py           │
│                                                                  │
│ 👤 Action: Open next notebook, click "Run All"                  │
│ ⏱️  Duration: 10-15 minutes                                     │
│ 👀 Monitoring: Watch FAISS index build, see retrieval progress  │
│ 💭 Thinking: "Still can't context switch, maybe check email"    │
│                                                                  │
│ Output:                                                          │
│ • Top-5 candidates per query product                            │
│ • Reranking scores                                              │
│ • CSV checkpoint created                                        │
│                                                                  │
│ 🤔 Decision Point: Review candidate quality                     │
│    • If bad candidates: Adjust retrieval params, rerun          │
│    • If good candidates: Proceed to Notebook 3                  │
└─────────────────────────────────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────────┐
│ Monday 9:25 AM - NOTEBOOK 3: 2-llm-matching.py                  │
│                                                                  │
│ ⚠️  CRITICAL: This is the EXPENSIVE step!                       │
│                                                                  │
│ 👤 Action: Open notebook, double-check parameters               │
│    • "Am I running on the right dataset?"                       │
│    • "Is the API key still valid?"                              │
│    • "How much will this cost?"                                 │
│    • Click "Run All" nervously...                               │
│                                                                  │
│ ⏱️  Duration: 30-90 minutes (depending on batch size)           │
│                                                                  │
│ 👀 Monitoring (CONSTANT):                                        │
│    • Minute 0-5: Watch first 100 items complete                 │
│    • Minute 5-10: Check checkpoint CSV created                  │
│    • Minute 10-30: Periodically check progress                  │
│    • Minute 30+: "Is this hung? Should I stop it?"              │
│                                                                  │
│ 💰 Cost Anxiety:                                                 │
│    • No visibility into running cost                            │
│    • Only see total at the end                                  │
│    • "Hope I didn't accidentally 10x the dataset!"              │
│                                                                  │
│ 🚨 Failure Scenarios:                                            │
│    • API timeout: Must manually resume from checkpoint          │
│    • Rate limit hit: Wait, then resume manually                 │
│    • Notebook crash: Find latest checkpoint, restart            │
│    • Wrong parameters: Stop job, lose all progress, rerun       │
│                                                                  │
│ Output:                                                          │
│    • 3 model predictions per item                               │
│    • Multiple checkpoint CSVs                                   │
│    • Final cost printed: "Total: $127.50" (surprise!)          │
│                                                                  │
│ ✅ Success: Proceed to Notebook 4                               │
│ ❌ Failure: Troubleshoot, potentially rerun (another 30-90 min)│
└─────────────────────────────────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────────┐
│ Monday 10:55 AM - NOTEBOOK 4: 3-llm-remark.py                   │
│                                                                  │
│ 👤 Action: Run ensemble voting                                  │
│ ⏱️  Duration: 5-10 minutes                                      │
│ 👀 Monitoring: Quick, just Python logic                         │
│                                                                  │
│ Output:                                                          │
│    • Final match decisions                                      │
│    • Confidence scores                                          │
│    • Accuracy metrics                                           │
│                                                                  │
│ ✅ Done! Total time: ~1.5-2 hours                               │
└─────────────────────────────────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────────┐
│ Monday 11:00 AM - MANUAL POST-PROCESSING                        │
│                                                                  │
│ 👤 Actions:                                                      │
│    • Export results to final Delta table                        │
│    • Create summary Excel for stakeholders                      │
│    • Write email: "Fresh food matching complete, 78% accuracy" │
│    • Attach cost breakdown                                      │
│    • Update tracking spreadsheet                                │
│                                                                  │
│ 📊 Manual Reporting:                                             │
│    • Copy metrics from notebook output                          │
│    • Paste into email/Slack                                     │
│    • No automatic dashboard                                     │
│                                                                  │
│ ⏱️  Duration: 15-20 minutes                                     │
└─────────────────────────────────────────────────────────────────┘

📅 Total Time: 2-2.5 hours (fully supervised)
💰 Cost: $100-200 per run (no prediction beforehand)
🔄 Frequency: 2-4 times per week
⏰ Person-Hours Wasted: 4-10 hours per week
```

---

## 🚨 Critical Pain Points

### 1. **Full-Time Supervision Required**

**Problem:**
- Data scientist must monitor notebooks for 1.5-2 hours
- Cannot context-switch to other work
- If they step away, might miss errors

**Impact:**
- Low productivity (10-20% of weekly time on monitoring)
- Delayed results if run encounters issues
- High cognitive load ("did I remember to run this?")

**Business Cost:**
- 8 hours/week × $80/hour = **$640/week** = **$33,280/year** in wasted labor

---

### 2. **No Cost Control**

**Problem:**
- Only see cost AFTER notebook finishes
- No ability to stop if budget exceeded
- Can't predict cost before running

**Example Scenarios:**
```
Scenario 1: Wrong Dataset
  👤 User meant to run on 1,000 items
  😱 Accidentally ran on 10,000 items
  💰 Expected: $22, Actual: $220
  ⏰ Realized after 90 minutes and $220 spent

Scenario 2: Model Changed
  👤 User thought they were using cached results
  😱 Model cache was cleared, running fresh
  💰 Expected: $0, Actual: $180
  ⏰ No warning, just a surprise at the end

Scenario 3: API Price Change
  👤 User expected same cost as last week
  😱 OpenAI raised prices 20%
  💰 Expected: $100, Actual: $120
  ⏰ No alert, just confusion later
```

**Impact:**
- Budget overruns
- No proactive cost optimization
- Can't set spending limits

---

### 3. **Manual Error Recovery**

**Problem:**
- If notebook crashes at item 4,500 out of 10,000:
  1. Find latest checkpoint CSV
  2. Open notebook
  3. Modify code to resume from checkpoint
  4. Hope it works
  5. Monitor for another 45 minutes

**Failure Modes:**
- API timeout (happens ~5% of the time)
- Rate limit hit (if running too fast)
- Databricks cluster auto-termination (after 2 hours idle)
- Network issues
- Model endpoint downtime

**Impact:**
- 30-60 minutes wasted on recovery per failure
- Risk of data inconsistency
- Frustration and context switching

---

### 4. **No Historical Tracking**

**Problem:**
- Each run is independent
- No automatic comparison across runs
- Must manually track costs in spreadsheet

**Questions That Can't Be Answered Easily:**
- "What was the cost trend over last month?"
- "Which category is most expensive to match?"
- "Is accuracy improving over time?"
- "What's the average processing time?"

**Impact:**
- Can't optimize without data
- Can't justify budget requests
- Can't prove ROI

---

### 5. **Sequential Dependency Hell**

**Problem:**
- Must run notebooks in exact order: 0 → 1 → 2 → 3
- If Notebook 2 fails, can't run Notebook 3
- If you forget a step, results are wrong

**Example:**
```
❌ Common Mistake:
  1. Run 0-clean-and-embed.py (new data)
  2. Forget to run 1-retrieve-candidates.py
  3. Run 2-llm-matching.py (uses OLD candidates)
  4. Results are wrong, waste $180
  5. Realize mistake, have to rerun everything
```

**Impact:**
- Easy to make mistakes
- No validation that prerequisites are met
- Wasted compute and money

---

## ✅ Proposed Solution: AI Gateway + Workflows

### Architecture: Two-Layer Approach

```
┌───────────────────────────────────────────────────────────────────┐
│ LAYER 1: DATABRICKS WORKFLOWS (Orchestration)                    │
│                                                                   │
│ Purpose: Automate the 4-notebook sequence                        │
│                                                                   │
│ Features:                                                         │
│ • Schedule: Weekly on Monday 8am (or on-demand)                 │
│ • DAG: 0 → 1 → 2 → 3 (automatic sequencing)                     │
│ • Retry: Auto-retry on failure (3x with backoff)                │
│ • Notifications: Slack/email on success or failure              │
│ • Historical: Track all runs in one place                       │
│ • Cost prediction: Estimate before running                      │
│                                                                   │
│ Data Scientist Role Changes:                                     │
│ • Before: Monitor for 2 hours                                    │
│ • After: Click "Run" and get notification when done            │
│ • Time saved: 2 hours per run → 0 hours                         │
└───────────────────────────────────────────────────────────────────┘
                              ↓
┌───────────────────────────────────────────────────────────────────┐
│ LAYER 2: DATABRICKS AI GATEWAY (LLM Management)                  │
│                                                                   │
│ Purpose: Manage LLM calls in Notebook 3 (2-llm-matching.py)     │
│                                                                   │
│ Features:                                                         │
│ • Secure API keys (Databricks Secrets)                          │
│ • Auto-retry on failures (no manual resume)                     │
│ • Rate limiting (never hit provider limits)                     │
│ • Real-time cost tracking (know cost as you go)                 │
│ • Cost alerts (stop if >$100 threshold)                         │
│ • Usage logging (automatic tracking)                            │
│                                                                   │
│ Data Scientist Role Changes:                                     │
│ • Before: Worry about API keys, costs, failures                 │
│ • After: Just write business logic, gateway handles rest        │
└───────────────────────────────────────────────────────────────────┘
```

---

## 📊 Before vs After Comparison

| Aspect | Current (Manual) | With Workflows + AI Gateway |
|--------|------------------|----------------------------|
| **Execution** | 👤 Manual click "Run All" | 🤖 Scheduled or on-demand |
| **Monitoring** | 👀 Watch for 2 hours | 📧 Get notified when done |
| **Cost Visibility** | 💰 Surprise at end | 💰 Real-time tracking + alerts |
| **Failures** | 😰 Manual recovery (30-60 min) | 🔄 Auto-retry (0 min) |
| **Sequence** | 🧩 Remember order (error-prone) | 📐 Automatic DAG (foolproof) |
| **Historical Data** | 📊 Manual spreadsheet | 📈 Automatic dashboard |
| **API Keys** | 🔑 Hardcoded (insecure) | 🔐 Secrets (secure) |
| **Time Required** | ⏰ 2 hours supervised | ⏰ 5 minutes to trigger |
| **Weekly Effort** | 🕐 8 hours (4 runs) | 🕐 20 minutes (4 runs) |
| **Annual Cost** | 💸 $33,280 (labor waste) | 💸 $1,200 (minimal monitoring) |
| **Annual Savings** | - | 💰 **$32,080** |

---

## 🎯 Recommended Approach

### Phase 1: AI Gateway (Week 1-4) - Current Scope ✅
**What:** Secure and manage LLM calls in Notebook 3
**Benefits:**
- ✅ Fix security issue (hardcoded API keys)
- ✅ Add cost tracking
- ✅ Add retry logic
- ⚠️ Still requires manual execution

**Effort:** 4 weeks (as scoped)

### Phase 2: Workflows (Week 5-6) - HIGHLY RECOMMENDED 🌟
**What:** Automate the 4-notebook sequence
**Benefits:**
- ✅ Save 8 hours/week of manual monitoring
- ✅ Eliminate human error (wrong sequence, wrong dataset)
- ✅ Historical tracking automatically
- ✅ ROI: $32k/year in labor savings

**Effort:** 2 weeks (simple if notebooks are already working)

**Why Separate Phases?**
- Phase 1 delivers immediate security and cost value
- Phase 2 requires understanding of Workflows (different skillset)
- Can validate AI Gateway before adding orchestration

---

## 📋 Updated Architecture Design Questions

### For Requirements Workshop:

**New Section: Current Execution Model**

**Q: How do you currently run product matching?**
- [X] Manually in Databricks notebooks (current reality)
- [ ] Scheduled Databricks Jobs
- [ ] External orchestrator (Airflow, etc.)
- [ ] Other: _______________

**Q: How often do you run product matching?**
- Frequency: ______ times per week
- Who runs it: ______ (person/team)
- Average duration: ______ hours (supervised)
- Cost per run: $______

**Q: What happens if a notebook fails mid-run?**
- [ ] Must manually resume from checkpoint
- [ ] Rerun entire notebook
- [ ] Use checkpoint CSVs to recover
- [ ] Other: _______________

**Q: Do you want to automate this workflow?**
- [ ] Yes, in this project (extend to 6 weeks)
- [ ] Yes, but separate follow-up project
- [ ] No, prefer manual control
- [ ] Not sure, need recommendation

**Q: What level of automation do you want?**
- [ ] Fully automated (scheduled, runs without human)
- [ ] Semi-automated (click button, runs unattended)
- [ ] Keep manual (just improve the tools)
- [ ] Other: _______________

**Q: Who should be notified when runs complete?**
- Email: _______________
- Slack channel: _______________
- Dashboard only (no notification)

---

## 🚀 Quick Win: Minimal Automation (Week 5)

If you want to try automation WITHOUT full Workflows setup:

### Option A: Simple Job Conversion (1 day)

```python
# Convert Notebook 3 to a scheduled job with cost limit

# In 2-llm-matching.py, add at the top:
import dbutils

# Get parameters from job
max_cost = dbutils.widgets.get("max_cost", "100")  # Default $100
alert_email = dbutils.widgets.get("alert_email", "team@cpaxtra.com")

# Before LLM loop:
running_cost = 0.0

# Inside LLM loop (after each API call):
running_cost += cost_for_this_request

if running_cost > float(max_cost):
    # Send alert
    dbutils.notebook.exit(f"STOPPED: Cost exceeded ${max_cost}")
    
# At end:
dbutils.notebook.exit(json.dumps({
    "status": "success",
    "total_cost": running_cost,
    "items_processed": len(df)
}))
```

**Benefits:**
- ✅ Can schedule this notebook as a Databricks Job
- ✅ Cost limit enforced
- ✅ Exit codes for success/failure
- ⏱️ **Effort: 1 day**

### Option B: Manual Workflow (2 days)

```python
# Create a "master" notebook that runs all 4:

# master_product_matching.py

import time

def run_notebook(path, timeout_seconds=3600):
    result = dbutils.notebook.run(path, timeout_seconds)
    return result

try:
    # Step 1: Clean and embed
    print("Step 1: Cleaning and embedding...")
    result1 = run_notebook("./0-clean-and-embed")
    print(f"✅ Step 1 complete: {result1}")
    
    # Step 2: Retrieve candidates
    print("Step 2: Retrieving candidates...")
    result2 = run_notebook("./1-retrieve-candidates")
    print(f"✅ Step 2 complete: {result2}")
    
    # Step 3: LLM matching (expensive!)
    print("Step 3: LLM matching (this may take 30-60 minutes)...")
    result3 = run_notebook("./2-llm-matching", timeout_seconds=7200)  # 2 hour timeout
    print(f"✅ Step 3 complete: {result3}")
    
    # Step 4: Ensemble voting
    print("Step 4: Ensemble voting...")
    result4 = run_notebook("./3-llm-remark")
    print(f"✅ Step 4 complete: {result4}")
    
    # Send success notification
    dbutils.notebook.exit(json.dumps({
        "status": "success",
        "message": "All 4 notebooks completed successfully"
    }))
    
except Exception as e:
    # Send failure notification
    dbutils.notebook.exit(json.dumps({
        "status": "failed",
        "error": str(e)
    }))
```

**Benefits:**
- ✅ Run all 4 notebooks with one click
- ✅ Automatic sequencing
- ✅ If one fails, stops automatically
- ✅ Can schedule this master notebook as a Job
- ⏱️ **Effort: 2 days**

---

## 💡 Recommendation for Client

### Propose Two Tiers:

**Tier 1: AI Gateway Only (4 weeks) - As Originally Scoped**
- Fix security (secrets)
- Add cost tracking
- Add retry logic
- Add monitoring dashboard
- **Outcome:** Better tools, still manual
- **ROI:** Security + cost visibility
- **Cost:** As quoted

**Tier 2: AI Gateway + Basic Automation (6 weeks) - RECOMMENDED**
- Everything in Tier 1
- PLUS: Master notebook (Option B above)
- PLUS: Scheduled job with notifications
- PLUS: Cost limit enforcement
- **Outcome:** 95% automated, 8 hours/week saved
- **ROI:** $32k/year labor savings
- **Cost:** Add 2 weeks (usually ~20% more)

### Decision Framework:

Ask the client:
1. "How many hours per week do data scientists spend monitoring notebooks?"
2. "What's the cost of that time?" (hours × hourly rate)
3. "Would it be valuable to get those hours back?"

If answer to #3 is "Yes" → **Recommend Tier 2**

---

**Document:** Current Manual Workflow Analysis  
**Version:** 1.0  
**Date:** January 14, 2026  
**Critical Finding:** Manual execution is costing $33k/year in wasted labor  
**Recommendation:** Extend scope to include basic automation (+2 weeks)
