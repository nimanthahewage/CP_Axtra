# Databricks Access Requirements

Based on the code analysis in the `extracted/` folder, here are all the Databricks Unity Catalog tables, workspaces, and resources that require access permissions.

## Unity Catalog Tables

### 1. **`dev.t4_aa_items_mapping.stg_item_map_embeddings`**
- **Type**: Staging table with embeddings
- **Purpose**: Contains pre-calculated embeddings for Makro and Lotus's items
- **Schema**: 
  - `item_id`
  - `item_desc`
  - `item_desc_cleaned`
  - `item_desc_embedding`
  - `entity_name` (values: 'lotuss', 'makro')
- **Used in**: `0-clean-and-embed.py`
- **Access Level Required**: READ

### 2. **`dev.t4_aa_items_mapping.item_master_lotuss`**
- **Type**: Master item table
- **Purpose**: Contains Lotus's item master data
- **Schema**:
  - `item` (item ID)
  - `item_desc` (item description)
- **Used in**: `1-retrieve-candidates.py`
- **Access Level Required**: READ

### 3. **`dev.sandbox_aa.sample_data`**
- **Type**: Sandbox table
- **Purpose**: Sample data table for Makro items (commented out write operations)
- **Used in**: 
  - `0-clean-and-embed.py` (write - commented)
  - `1-retrieve-candidates.py` (read)
- **Access Level Required**: READ/WRITE

### 4. **`dev.sandbox_aa.sample_candidates`**
- **Type**: Sandbox table
- **Purpose**: Stores candidate matches from retrieval and reranking
- **Used in**: 
  - `1-retrieve-candidates.py` (write - commented)
  - `2-llm-matching.py` (read)
- **Access Level Required**: READ/WRITE

### 5. **`dev.sandbox_aa.sample_vote_result`**
- **Type**: Sandbox table
- **Purpose**: Stores voting results from LLM matching ensemble
- **Used in**: 
  - `2-llm-matching.py` (write - commented)
  - `3-llm-remark.py` (read)
- **Access Level Required**: READ/WRITE

## Databricks Workspace Paths

### User Workspace Directory
**Base Path**: `/Workspace/Users/suchanuch.piriyasatit@lotuss.com/`

#### Required Notebooks/Scripts:
1. **`/Workspace/Users/suchanuch.piriyasatit@lotuss.com/aa-ds-competitor-pricing-analysis/match_freshfood/clean_utils`**
   - Purpose: Text cleaning utilities
   - Used in: `0-clean-and-embed.py`

2. **`/Workspace/Users/suchanuch.piriyasatit@lotuss.com/aa-ds-competitor-pricing-analysis/match_freshfood/embedding_utils`**
   - Purpose: Embedding generation utilities
   - Used in: `0-clean-and-embed.py`

3. **`/Workspace/Users/suchanuch.piriyasatit@lotuss.com/aa-ds-competitor-pricing-analysis/match_freshfood/retrieve_rerank`**
   - Purpose: FAISS retrieval and cross-encoder reranking
   - Used in: `1-retrieve-candidates.py`

4. **`/Workspace/Users/suchanuch.piriyasatit@lotuss.com/aa-ds-competitor-pricing-analysis/match_freshfood/llm_match`**
   - Purpose: LLM matching logic
   - Used in: `2-llm-matching.py`

5. **`/Workspace/Users/suchanuch.piriyasatit@lotuss.com/aa-ds-competitor-pricing-analysis/match_freshfood/llm_multivote_ensemble`**
   - Purpose: Multi-model voting ensemble
   - Used in: `2-llm-matching.py`

6. **`/Workspace/Users/suchanuch.piriyasatit@lotuss.com/aa-ds-competitor-pricing-analysis/match_freshfood/llm_remark`**
   - Purpose: LLM remark generation
   - Used in: `3-llm-remark.py`

### Checkpoint/Result Directories
**Base Path**: `/Workspace/Users/suchanuch.piriyasatit@lotuss.com/Product Mapping/result_files/`

#### Required Write Access to:
1. **`/Workspace/Users/suchanuch.piriyasatit@lotuss.com/Product Mapping/result_files/item_mapping/sample_candidates.csv`**
   - Purpose: Checkpoint file for candidate retrieval

2. **`/Workspace/Users/suchanuch.piriyasatit@lotuss.com/Product Mapping/result_files/sample_result_single/`**
   - Purpose: Checkpoint directory for single LLM results

3. **`/Workspace/Users/suchanuch.piriyasatit@lotuss.com/Product Mapping/result_files/sample_candidates_2/`**
   - Purpose: Checkpoint directory for multi-LLM results

4. **`/Workspace/Users/suchanuch.piriyasatit@lotuss.com/Product Mapping/result_files/sample_remark.csv`**
   - Purpose: Checkpoint file for LLM remarks

## DBFS Access

The code includes logic to handle DBFS paths (converting `dbfs:/` to `/dbfs/`), though no explicit DBFS paths are currently used in the example notebooks. Ensure general DBFS access is available for:
- Checkpoint files
- Temporary data storage
- File-based operations

## External API Access

### LLM Gateway API
- **API URL**: `https://api.cpaxtra.info/v1/standard/inference`
- **API Key**: `llm_gw_PqzEcpC6qJohXAVxTtEFZQWOwRjI4qTy`
- **Models Used**:
  - `gpt-4o` (OpenAI)
  - `gpt-5-mini` (OpenAI)
  - `meta-llama/Llama-3.3-70B-Instruct-Turbo` (Together AI)
  - `gemini-2.5-flash` (Google)
- **Purpose**: LLM-based product matching and remark generation

## Python Libraries Required

The code uses the following Python packages that may need to be installed on the cluster:
- `sentence-transformers` (for embedding generation)
- `faiss-cpu` (for vector similarity search)
- `tqdm` (for progress bars)
- Standard libraries: `pandas`, `numpy`, `pyspark`, `requests`

## Summary of Access Requirements

| Resource Type | Resource Name | Access Level | Priority |
|---------------|---------------|--------------|----------|
| Unity Catalog Schema | `dev.t4_aa_items_mapping` | READ | HIGH |
| Unity Catalog Schema | `dev.sandbox_aa` | READ/WRITE | HIGH |
| Workspace Folder | `/Workspace/Users/suchanuch.piriyasatit@lotuss.com/aa-ds-competitor-pricing-analysis/` | READ/EXECUTE | HIGH |
| Workspace Folder | `/Workspace/Users/suchanuch.piriyasatit@lotuss.com/Product Mapping/result_files/` | READ/WRITE | HIGH |
| DBFS | General access | READ/WRITE | MEDIUM |
| External API | `https://api.cpaxtra.info/v1/standard/inference` | API Key required | HIGH |

## Notes

1. **Catalog Hierarchy**: All tables are in the `dev` catalog under either `t4_aa_items_mapping` or `sandbox_aa` schemas.
2. **No MLflow Experiments Found**: The code does not reference MLflow experiments or model registry.
3. **No Feature Store Found**: The code does not use Databricks Feature Store.
4. **User-Specific Paths**: The workspace paths are currently tied to user `suchanuch.piriyasatit@lotuss.com`. These may need to be updated for different users or environments.
5. **Commented Write Operations**: Several `saveAsTable()` operations are commented out in the notebooks, suggesting these are example/test notebooks that don't persist results by default.

## Recommended Actions

1. ✅ Request READ access to `dev.t4_aa_items_mapping` schema
2. ✅ Request READ/WRITE access to `dev.sandbox_aa` schema (or create new schema for your team)
3. ✅ Verify access to the workspace notebooks under user `suchanuch.piriyasatit@lotuss.com`
4. ✅ Create dedicated workspace folders for your team's checkpoints and results
5. ✅ Verify API key is valid and has appropriate quotas for the LLM Gateway
6. ✅ Test cluster access to install required Python libraries
