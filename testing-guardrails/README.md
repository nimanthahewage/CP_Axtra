# Guardrails Testing Notebooks

This folder contains simplified notebooks for testing the Databricks Meta Llama 3.3 70B endpoint.

## Purpose
- Test the Databricks Foundation Model endpoint
- Validate guardrails configuration (PII detection, safety filters)
- Monitor inference tables and cost tracking
- **Skip data preparation** - use existing cleaned tables

## Notebooks

### 1. `0-setup-endpoints-test.py`
- Test connectivity to Databricks Meta Llama 3.3 70B endpoint
- Validate endpoint status and configuration
- Basic inference test

### 2. `1-test-single-endpoint.py`
- Test endpoint with sample product matching data
- View guardrails in action (if configured)
- Check inference table logging
- Batch test with multiple items

### 3. `2-test-all-endpoints-comparison.py`
- Test endpoint with multiple product matching scenarios
- Performance and cost analysis
- Validate inference table logging

## Endpoint Configuration

**Currently Using:**
- Endpoint: `databricks-meta-llama-3-3-70b-instruct`
- URL: `https://adb-7239123691674759.19.azuredatabricks.net/serving-endpoints/databricks-meta-llama-3-3-70b-instruct/invocations`
- Authentication: Workspace authentication (no API keys needed)

**Note:** The notebooks previously tested 3 endpoints (GPT-4o, Llama, Gemini). That code has been commented out for future reference.

## Data Tables Used

Using pre-cleaned tables (read-only):
```
dev.t4_aa_items_mapping.dbk_sample_data         # Source items
dev.t4_aa_items_mapping.dbk_sample_candidates   # Retrieval results
dev.t4_aa_items_mapping.dbk_sample_vote_result  # Ensemble results
```

## Expected Inference Table

Once the endpoint is configured with inference tables enabled:
```
cpaxtra_ai.product_matching.llama_inference_table
```

## Professional Formatting

All notebooks have been updated to remove emojis for professional use.
