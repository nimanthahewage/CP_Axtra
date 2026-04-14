# 🎯 Quick Reference: Week 1-2 Setup Commands

## 📋 Prerequisites
```bash
# Install Databricks CLI
pip install databricks-cli

# Configure authentication
databricks configure --token
# Enter: Host URL + Personal Access Token
```

---

## 1️⃣ Create Secrets (Terminal)

```bash
# Create scope
databricks secrets create-scope --scope product-matching-secrets

# Add API key
databricks secrets put --scope product-matching-secrets --key fmapi-key
# Paste: llm_gw_PqzEcpC6qJohXAVxTtEFZQWOwRjI4qTy

# Verify
databricks secrets list --scope product-matching-secrets

# Grant team access
databricks secrets put-acl \
  --scope product-matching-secrets \
  --principal "data-scientists" \
  --permission READ
```

---

## 2️⃣ Create Tables (Databricks SQL Editor)

```sql
-- Create catalog & schema
CREATE CATALOG IF NOT EXISTS ai_gateway;
CREATE SCHEMA IF NOT EXISTS ai_gateway.product_matching;

-- Create metrics table
CREATE TABLE IF NOT EXISTS ai_gateway.product_matching.job_metrics (
  job_id STRING,
  job_name STRING,
  start_time TIMESTAMP,
  end_time TIMESTAMP,
  duration_minutes INT,
  total_items INT,
  total_requests INT,
  total_prompt_tokens BIGINT,
  total_completion_tokens BIGINT,
  total_tokens BIGINT,
  gpt4o_requests INT,
  gpt4o_cost DECIMAL(10,4),
  llama70b_requests INT,
  llama70b_cost DECIMAL(10,4),
  gemini25_requests INT,
  gemini25_cost DECIMAL(10,4),
  total_cost DECIMAL(10,4),
  avg_latency_ms INT,
  p95_latency_ms INT,
  error_count INT,
  retry_count INT,
  error_rate DECIMAL(5,4),
  matches_found INT,
  no_matches INT,
  match_rate DECIMAL(5,4),
  user STRING,
  notebook_path STRING,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP()
) USING DELTA;

-- Verify
SHOW TABLES IN ai_gateway.product_matching;
```

---

## 3️⃣ Grant Permissions (SQL Editor)

```sql
-- Grant access to monitoring
GRANT USE CATALOG ON CATALOG ai_gateway TO `data-scientists`;
GRANT USE SCHEMA ON SCHEMA ai_gateway.product_matching TO `data-scientists`;
GRANT SELECT, MODIFY ON SCHEMA ai_gateway.product_matching TO `data-scientists`;

-- Grant access to source data
GRANT SELECT ON SCHEMA dev.t4_aa_items_mapping TO `data-scientists`;
GRANT SELECT ON TABLE dev.t4_aa_items_mapping.stg_item_map_embeddings TO `data-scientists`;
GRANT SELECT ON TABLE dev.t4_aa_items_mapping.item_master_lotuss TO `data-scientists`;
GRANT ALL PRIVILEGES ON SCHEMA dev.sandbox_aa TO `data-scientists`;
```

---

## 4️⃣ Upload Notebooks (Databricks UI)

1. **Workspace** → `/Workspace/Shared/`
2. Right-click → **Create** → **Folder**: `ai-gateway-product-matching`
3. Upload notebooks:
   - `guardrails.py` (from setup-notebooks/)
   - `monitoring.py` (from setup-notebooks/)
   - `2-llm-matching-enhanced.py` (from setup-notebooks/)

---

## 5️⃣ Test Setup (Databricks Notebook)

```python
# Test 1: Secrets
api_key = dbutils.secrets.get("product-matching-secrets", "fmapi-key")
print(f"✅ Secret loaded (length: {len(api_key)})")

# Test 2: Guardrails
%run /Workspace/Shared/ai-gateway-product-matching/guardrails
safe_prompt = apply_guardrails("Test product: CP Bologna 200g")
print("✅ Guardrails work!")

# Test 3: Monitoring
%run /Workspace/Shared/ai-gateway-product-matching/monitoring
monitor = GatewayMonitor(job_id="test_001", job_name="Test")
monitor.log_request("gpt4o", {"prompt_tokens": 150, "completion_tokens": 30}, 1200)
monitor.log_match(True)
monitor.print_summary()
print("✅ Monitoring works!")

# Test 4: Tables exist
spark.sql("SELECT COUNT(*) FROM ai_gateway.product_matching.job_metrics").show()
print("✅ Tables accessible!")
```

---

## 6️⃣ Run Small Test Batch

```python
# In enhanced matching notebook:
df_candidates = spark.table("dev.sandbox_aa.sample_candidates")

API_URL = "https://api.cpaxtra.info/v1/standard/inference"
GATEWAY_API_KEY = dbutils.secrets.get("product-matching-secrets", "fmapi-key")

models = [("gpt4o", "openai", "gpt-4o")]

df_result = run_multiple_llms(
    df_candidates,
    api_url=API_URL,
    api_key=GATEWAY_API_KEY,
    model_configs=models,
    instruction=LOOSE_MATCH_INSTRUCTION,
    n_groups=10,  # ⚠️ ONLY 10 ITEMS FOR TESTING
    k_candidates=10,
    verbose=True,
    checkpoint_every=5,
    base_checkpoint_dir='/Workspace/Shared/ai-gateway-product-matching/test',
    resume=False
)

print("✅ Test batch completed!")
```

---

## 🎯 Key Paths

| Resource | Path |
|----------|------|
| **Secrets Scope** | `product-matching-secrets` |
| **Monitoring Table** | `ai_gateway.product_matching.job_metrics` |
| **Guardrails Notebook** | `/Workspace/Shared/ai-gateway-product-matching/guardrails` |
| **Monitoring Notebook** | `/Workspace/Shared/ai-gateway-product-matching/monitoring` |
| **Enhanced Pipeline** | `/Workspace/Shared/ai-gateway-product-matching/2-llm-matching-enhanced` |
| **Source Data** | `dev.t4_aa_items_mapping.stg_item_map_embeddings` |
| **Sandbox Tables** | `dev.sandbox_aa.*` |

---

## 📊 Verify Completion

```sql
-- Check if setup is complete
SELECT 
  'Secrets' as component,
  CASE WHEN COUNT(*) > 0 THEN '✅' ELSE '❌' END as status
FROM (SELECT 1 WHERE EXISTS (
  SELECT 1 FROM information_schema.catalogs WHERE catalog_name = 'ai_gateway'
))

UNION ALL

SELECT 
  'Tables' as component,
  CASE WHEN COUNT(*) = 2 THEN '✅' ELSE '❌' END as status
FROM information_schema.tables 
WHERE table_schema = 'product_matching' 
  AND table_catalog = 'ai_gateway'

UNION ALL

SELECT 
  'Data Access' as component,
  CASE WHEN COUNT(*) > 0 THEN '✅' ELSE '❌' END as status
FROM dev.t4_aa_items_mapping.stg_item_map_embeddings
LIMIT 1;
```

---

## 🆘 Common Issues

| Issue | Solution |
|-------|----------|
| "Secret not found" | Re-run `databricks secrets create-scope` |
| "Permission denied" | Run GRANT commands in SQL |
| "Notebook import fails" | Check path starts with `/Workspace/` |
| "Table doesn't exist" | Re-run CREATE TABLE commands |

---

## 📧 Need Help?

1. **Check logs**: Notebook → View → Show Debug Console
2. **Verify paths**: Use Tab autocomplete in notebooks
3. **Test permissions**: Run `SHOW GRANTS ON CATALOG ai_gateway`
4. **Contact support**: Platform team for access issues

---

**Status Check:** ✅ = Complete | ⚠️ = In Progress | ❌ = Not Started

- [ ] CLI installed & configured
- [ ] Secrets created
- [ ] Tables created
- [ ] Notebooks uploaded
- [ ] Permissions granted
- [ ] Test batch successful
