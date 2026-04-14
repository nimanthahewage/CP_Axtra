# 🚀 Week 1-2 Setup Guide: AI Gateway Core Components

**Date:** January 19, 2026  
**Approach:** Enhance existing FMAPI setup with monitoring, guardrails, and secrets management

---

## 📋 Overview

We're taking **Approach A** (recommended): Keep the existing FMAPI Gateway and add Databricks monitoring layer around it. This is faster, less risky, and fits your 4-week timeline.

### What We're Building:
1. ✅ **Secrets Management** - Move API keys to Databricks Secrets
2. ✅ **Monitoring Tables** - Track costs, performance, match quality
3. ✅ **Guardrails** - Input validation and optional PII detection
4. ✅ **Enhanced Pipeline** - Updated notebooks with monitoring integration

---

## 🗓️ Week 1: Requirements & Design

### **Day 1-2: Analysis & Requirements Workshop**

#### Analyze Current Setup
Your team currently uses:
- **API**: `https://api.cpaxtra.info/v1/standard/inference`
- **Models**: GPT-4o, Llama-3.3-70B, Gemini-2.5-Flash
- **Issue**: Hardcoded API key: `llm_gw_PqzEcpC6qJohXAVxTtEFZQWOwRjI4qTy` ❌

#### Questions for Workshop:
1. **Volume**: How many items do you process per batch? (Daily/Weekly?)
2. **Cost**: What's your current monthly FMAPI spend?
3. **Alerts**: What cost threshold should trigger alerts?
4. **Access**: Who needs dashboard access? (Data Scientists, Managers, Finance?)
5. **PII**: Do product descriptions ever contain customer data?

### **Day 3-4: Design Architecture**

Use the design from `PROJECT_SCOPE_ALIGNED.md`:
- Batch-optimized monitoring (not real-time)
- Simplified guardrails (product names are controlled input)
- Daily dashboard refresh (not 24/7)

### **Day 5: Design Review & Sign-off**

Present to stakeholders and get approval to proceed.

---

## 🗓️ Week 2: Implementation

### **Step 1: Secrets Management** 🔐

#### **Option A: Using Databricks CLI** (Recommended)

1. **Install Databricks CLI:**
```bash
pip install databricks-cli
```

2. **Configure CLI:**
```bash
databricks configure --token
```
It will prompt for:
- **Host**: `https://your-workspace.databricks.com`
- **Token**: (Get from UI: User Settings → Developer → Access Tokens → Generate New Token)

3. **Create Secret Scope:**
```bash
databricks secrets create-scope --scope product-matching-secrets
```

4. **Add API Key:**
```bash
# This opens your default editor
databricks secrets put --scope product-matching-secrets --key fmapi-key

# Paste the key when editor opens: llm_gw_PqzEcpC6qJohXAVxTtEFZQWOwRjI4qTy
# Save and close editor
```

5. **Verify:**
```bash
databricks secrets list --scope product-matching-secrets
# Should show: fmapi-key
```

6. **Grant Access:**
```bash
# Grant your team READ access (replace with actual group name)
databricks secrets put-acl \
  --scope product-matching-secrets \
  --principal "data-scientists" \
  --permission READ
```

#### **Option B: Using Databricks UI** (Limited)

⚠️ Note: Secret creation requires CLI, but you can view in UI:

1. Go to **Settings** → **Admin Console** → **Secrets**
2. You'll see `product-matching-secrets` scope after CLI creation

---

### **Step 2: Create Monitoring Tables** 📊

#### **Via Databricks SQL Editor:**

1. **Open SQL Editor**: Left sidebar → **SQL Editor** button

2. **Create Catalog & Schema:**
```sql
-- Copy and run this entire block
CREATE CATALOG IF NOT EXISTS ai_gateway 
COMMENT 'AI Gateway monitoring and metrics';

CREATE SCHEMA IF NOT EXISTS ai_gateway.product_matching
COMMENT 'Product matching pipeline metrics';

-- Verify creation
SHOW SCHEMAS IN ai_gateway;
```

3. **Create Job Metrics Table:**
```sql
CREATE TABLE IF NOT EXISTS ai_gateway.product_matching.job_metrics (
  -- Identifiers
  job_id STRING COMMENT 'Unique identifier for each batch job',
  job_name STRING COMMENT 'Friendly name',
  start_time TIMESTAMP COMMENT 'Job start timestamp',
  end_time TIMESTAMP COMMENT 'Job completion timestamp',
  duration_minutes INT COMMENT 'Total job duration',
  
  -- Volume metrics
  total_items INT COMMENT 'Number of items processed',
  total_requests INT COMMENT 'Total LLM API calls made',
  
  -- Token usage
  total_prompt_tokens BIGINT COMMENT 'Total input tokens',
  total_completion_tokens BIGINT COMMENT 'Total output tokens',
  total_tokens BIGINT COMMENT 'Sum of prompt + completion tokens',
  
  -- Cost tracking per model
  gpt4o_requests INT COMMENT 'Number of GPT-4o requests',
  gpt4o_cost DECIMAL(10,4) COMMENT 'Total cost for GPT-4o ($)',
  llama70b_requests INT COMMENT 'Number of Llama-70B requests',
  llama70b_cost DECIMAL(10,4) COMMENT 'Total cost for Llama-70B ($)',
  gemini25_requests INT COMMENT 'Number of Gemini-2.5 requests',
  gemini25_cost DECIMAL(10,4) COMMENT 'Total cost for Gemini-2.5 ($)',
  total_cost DECIMAL(10,4) COMMENT 'Total cost across all models ($)',
  
  -- Performance metrics
  avg_latency_ms INT COMMENT 'Average response time per request',
  p95_latency_ms INT COMMENT '95th percentile latency',
  
  -- Error tracking
  error_count INT COMMENT 'Number of failed requests',
  retry_count INT COMMENT 'Number of retries performed',
  error_rate DECIMAL(5,4) COMMENT 'error_count / total_requests',
  
  -- Business metrics
  matches_found INT COMMENT 'Items with successful matches',
  no_matches INT COMMENT 'Items with no match found',
  match_rate DECIMAL(5,4) COMMENT 'matches_found / total_items',
  
  -- Metadata
  user STRING COMMENT 'User who ran the job',
  notebook_path STRING COMMENT 'Path to notebook executed',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP()
) 
USING DELTA
COMMENT 'Batch job metrics for product matching pipeline'
TBLPROPERTIES (
  'delta.enableChangeDataFeed' = 'true',
  'delta.autoOptimize.optimizeWrite' = 'true'
);
```

4. **Create Request Logs Table (Optional - for debugging):**
```sql
CREATE TABLE IF NOT EXISTS ai_gateway.product_matching.request_logs (
  request_id STRING COMMENT 'Unique request identifier',
  job_id STRING COMMENT 'Parent job identifier',
  timestamp TIMESTAMP COMMENT 'Request timestamp',
  
  model_name STRING COMMENT 'Model used (gpt4o, llama70b, gemini25)',
  item_id STRING COMMENT 'Product item being matched',
  
  prompt_tokens INT COMMENT 'Input tokens',
  completion_tokens INT COMMENT 'Output tokens',
  total_tokens INT COMMENT 'Total tokens',
  
  latency_ms INT COMMENT 'Response time in milliseconds',
  
  status STRING COMMENT 'success, error, retry',
  error_message STRING COMMENT 'Error details if failed',
  http_status_code INT COMMENT 'HTTP response code',
  
  has_match BOOLEAN COMMENT 'Whether a match was found',
  match_confidence DECIMAL(5,4) COMMENT 'Confidence score if available',
  
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP()
) 
USING DELTA
PARTITIONED BY (DATE(timestamp), model_name)
COMMENT 'Detailed request-level logs for troubleshooting'
TBLPROPERTIES (
  'delta.enableChangeDataFeed' = 'true',
  'delta.autoOptimize.optimizeWrite' = 'true',
  'delta.deletedFileRetentionDuration' = 'interval 7 days'
);
```

5. **Verify Tables:**
```sql
SHOW TABLES IN ai_gateway.product_matching;

DESCRIBE TABLE EXTENDED ai_gateway.product_matching.job_metrics;
```

---

### **Step 3: Create Notebooks** 📓

#### **A. Create Workspace Folder**

1. Open **Workspace** in left sidebar
2. Navigate to `/Workspace/Shared/`
3. Right-click → **Create** → **Folder**
4. Name: `ai-gateway-product-matching`

#### **B. Upload Guardrails Notebook**

1. Right-click the folder → **Create** → **Notebook**
2. Name: `guardrails`
3. Language: **Python**
4. Copy content from: `setup-notebooks/guardrails.py` (I created this above)
5. Or **Import** the file directly:
   - Right-click folder → **Import**
   - Upload `setup-notebooks/guardrails.py`

#### **C. Upload Monitoring Notebook**

1. Right-click the folder → **Create** → **Notebook**
2. Name: `monitoring`
3. Language: **Python**
4. Copy content from: `setup-notebooks/monitoring.py` (I created this above)

#### **D. Create Enhanced Matching Notebook**

1. Right-click the folder → **Create** → **Notebook**
2. Name: `2-llm-matching-enhanced`
3. Language: **Python**
4. Copy content from: `setup-notebooks/2-llm-matching-enhanced.py` (I created this above)

---

### **Step 4: Test the Setup** 🧪

#### **Test 1: Verify Secrets Access**

Create a test notebook and run:
```python
# Test secret access
try:
    api_key = dbutils.secrets.get(scope="product-matching-secrets", key="fmapi-key")
    print(f"✅ Secret loaded successfully (length: {len(api_key)})")
except Exception as e:
    print(f"❌ Failed to load secret: {e}")
```

#### **Test 2: Run Guardrails**

```python
%run /Workspace/Shared/ai-gateway-product-matching/guardrails

# Test valid input
test_prompt = "Query: CP บาโลน่าหมู 200 ก.\nCandidates: 1. ซีพี บาโลนาหมู"
safe_prompt = apply_guardrails(test_prompt)
print("✅ Guardrails work!")

# Test invalid input (should fail)
try:
    apply_guardrails("x" * 3000)
except ValueError as e:
    print(f"✅ Length validation works: {e}")
```

#### **Test 3: Initialize Monitor**

```python
%run /Workspace/Shared/ai-gateway-product-matching/monitoring

# Test monitoring
monitor = GatewayMonitor(job_id="test_001", job_name="Test Run")

# Simulate some requests
monitor.log_request(
    model="gpt4o",
    tokens={"prompt_tokens": 150, "completion_tokens": 30},
    latency_ms=1200
)
monitor.log_match(has_match=True)

# Print summary
monitor.print_summary()

# Test saving (comment out if you don't want test data)
# monitor.save_metrics()
```

#### **Test 4: Run Small Batch**

```python
# In 2-llm-matching-enhanced notebook:
# Set n_groups=10 to process only 10 items as a test

df_result = run_multiple_llms(
    df_candidates,
    api_url=API_URL,
    api_key=GATEWAY_API_KEY,
    model_configs=[models[0]],  # Just GPT-4o for testing
    instruction=LOOSE_MATCH_INSTRUCTION,
    n_groups=10,  # ⚠️ ONLY 10 ITEMS FOR TESTING
    k_candidates=10,
    verbose=True,
    checkpoint_every=5,
    base_checkpoint_dir=f'/Workspace/Shared/ai-gateway-product-matching/test_checkpoints',
    resume=False,
    debug=True
)
```

---

### **Step 5: Grant Unity Catalog Access** 🔐

Ensure your team can access the tables:

```sql
-- Grant access to monitoring catalog
GRANT USE CATALOG ON CATALOG ai_gateway TO `data-scientists`;
GRANT USE SCHEMA ON SCHEMA ai_gateway.product_matching TO `data-scientists`;
GRANT SELECT, MODIFY ON SCHEMA ai_gateway.product_matching TO `data-scientists`;

-- Grant access to source data tables
GRANT SELECT ON SCHEMA dev.t4_aa_items_mapping TO `data-scientists`;
GRANT SELECT ON TABLE dev.t4_aa_items_mapping.stg_item_map_embeddings TO `data-scientists`;
GRANT SELECT ON TABLE dev.t4_aa_items_mapping.item_master_lotuss TO `data-scientists`;

-- Grant access to sandbox
GRANT ALL PRIVILEGES ON SCHEMA dev.sandbox_aa TO `data-scientists`;
```

Replace `data-scientists` with your actual group/principal name.

---

## ✅ Week 2 Checklist

By end of Week 2, you should have:

- [ ] ✅ Databricks CLI installed and configured
- [ ] ✅ Secret scope `product-matching-secrets` created
- [ ] ✅ FMAPI key stored in secrets (no hardcoded keys)
- [ ] ✅ Catalog `ai_gateway` created
- [ ] ✅ Schema `ai_gateway.product_matching` created
- [ ] ✅ Table `job_metrics` created
- [ ] ✅ Table `request_logs` created (optional)
- [ ] ✅ Workspace folder `/Workspace/Shared/ai-gateway-product-matching/` created
- [ ] ✅ `guardrails` notebook uploaded and tested
- [ ] ✅ `monitoring` notebook uploaded and tested
- [ ] ✅ `2-llm-matching-enhanced` notebook created
- [ ] ✅ Small test batch run successfully (10 items)
- [ ] ✅ Metrics saved to monitoring table
- [ ] ✅ Unity Catalog permissions granted

---

## 🎯 What You've Achieved

### Before (Current State):
```python
# ❌ Hardcoded API key
GATEWAY_API_KEY = "llm_gw_PqzEcpC6qJohXAVxTtEFZQWOwRjI4qTy"

# ❌ No validation
response = requests.post(API_URL, json=payload, headers=headers)

# ❌ No monitoring
# (just checkpoints to CSV files)
```

### After (Enhanced):
```python
# ✅ Secure secrets
GATEWAY_API_KEY = dbutils.secrets.get("product-matching-secrets", "fmapi-key")

# ✅ Guardrails
safe_prompt = apply_guardrails(prompt)

# ✅ Monitoring
monitor.log_request(model="gpt4o", tokens={...}, latency_ms=1200)
monitor.save_metrics()  # → Delta table for dashboard
```

---

## 📊 Next Steps (Week 3-4)

1. **Create Databricks SQL Dashboard** (4 panels: cost, performance, quality, errors)
2. **Set up alerts** (e.g., email when daily cost > $100)
3. **Full batch testing** (run 10,000 items)
4. **Documentation** (requirements doc, design doc, KT materials)
5. **Knowledge Transfer** (4 sessions with team)

---

## 🆘 Troubleshooting

### Issue: "Secret scope not found"
```bash
# List all scopes
databricks secrets list-scopes

# If missing, create it:
databricks secrets create-scope --scope product-matching-secrets
```

### Issue: "Permission denied on catalog"
```sql
-- Check current permissions
SHOW GRANTS ON CATALOG ai_gateway;

-- Grant yourself admin
GRANT ALL PRIVILEGES ON CATALOG ai_gateway TO `your.email@company.com`;
```

### Issue: "Cannot import notebook"
- Check path is correct: `/Workspace/Shared/ai-gateway-product-matching/guardrails`
- Ensure notebook language is Python (not SQL)
- Try running cells individually first

### Issue: "Cost seems wrong"
```python
# Check pricing configuration in monitoring.py
MODEL_PRICING = {
    "gpt4o": {"input": 2.50, "output": 10.00},  # $ per 1M tokens
    ...
}
# Update if FMAPI has different pricing
```

---

## 📧 Support

For issues during setup:
- **Databricks Docs**: https://docs.databricks.com/security/secrets/index.html
- **Unity Catalog**: https://docs.databricks.com/data-governance/unity-catalog/index.html
- **Your Team**: Contact data platform team for permissions

---

**Ready to start Week 3?** → See `WEEK_3-4_DASHBOARD_GUIDE.md` (coming next)
