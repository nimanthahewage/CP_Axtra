# Testing Guardrails - Quick Reference

## Setup Sequence

### 1. Prerequisites (Before Running Notebooks)
```bash
# Create secret scope
databricks secrets create-scope product-matching-secrets

# Add API keys
databricks secrets put-secret product-matching-secrets openai-key
databricks secrets put-secret product-matching-secrets together-key  
databricks secrets put-secret product-matching-secrets google-key
```

### 2. Create Endpoints (via UI or CLI)

**UI Path:** Databricks Workspace → Machine Learning → Serving → Create Serving Endpoint

**Or use CLI commands from your task list**

### 3. Run Test Notebooks (in order)

1. **`0-setup-endpoints-test.py`** - Verify everything is configured
2. **`1-test-single-endpoint.py`** - Deep dive on one model
3. **`2-test-all-endpoints-comparison.py`** - Compare all 3 models

## Expected Outcomes

### After Running Notebook 0:
- ✅ All 3 endpoints show as "READY"
- ✅ Secrets are accessible
- ✅ Test requests return responses

### After Running Notebook 1:
- ✅ Product matching prompts work correctly
- ✅ Inference tables are logging (if configured)
- ✅ Cost per request calculated
- ⚠️ PII guardrails may need manual configuration

### After Running Notebook 2:
- ✅ All 3 models return results
- ✅ Performance comparison complete
- ✅ Cost projections available
- ✅ Consensus/voting analysis done

## Troubleshooting

### "Endpoint not found"
- Check endpoint name matches exactly
- Verify endpoint was created in UI
- Check endpoint status (should be "READY")

### "Secret not found"
- Run secret creation commands
- Verify scope name: `product-matching-secrets`
- Check permissions on secret scope

### "Inference table does not exist"
- This is expected if not configured yet
- Edit endpoint → Enable "Inference tables"
- Set catalog: `cpaxtra_ai`, schema: `product_matching`

### "PII not blocked"
- Guardrails may not be enabled on endpoint
- Edit endpoint → Enable AI Gateway features
- Configure PII detection and safety filters

## Data Tables Reference

### Input Data (Read-Only):
```
dev.t4_aa_items_mapping.dbk_sample_data         # Source products
dev.t4_aa_items_mapping.dbk_sample_candidates   # Retrieved candidates  
dev.t4_aa_items_mapping.dbk_sample_vote_result  # Ensemble voting results
```

### Output Tables (Auto-Created):
```
cpaxtra_ai.product_matching.gpt4o_inference_table    # GPT-4o logs
cpaxtra_ai.product_matching.llama_inference_table    # Llama logs
cpaxtra_ai.product_matching.gemini_inference_table   # Gemini logs
```

## Next Steps After Testing

1. **Document findings** in your project notes:
   - Which model performed best?
   - What's the consensus rate?
   - Acceptable cost per item?

2. **Configure production settings:**
   - Enable guardrails on all endpoints
   - Set appropriate rate limits
   - Configure inference tables for monitoring

3. **Build monitoring dashboard:**
   - Use Lakeview to visualize inference tables
   - Track costs, latency, success rates
   - Set up alerts for failures

4. **Integrate into main workflow:**
   - Update `2-llm-matching-enhanced.py` to use endpoints
   - Remove hardcoded API keys
   - Add error handling and retries
