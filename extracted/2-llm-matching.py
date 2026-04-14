# Converted from Databricks notebook: match_freshfood/example_notebooks/2-llm-matching.python
# Original file: match_freshfood.dbc


# COMMAND ----------
# Cell 1

# !pip install tqdm

# COMMAND ----------
# Cell 2

%run /Workspace/Users/suchanuch.piriyasatit@lotuss.com/aa-ds-competitor-pricing-analysis/match_freshfood/llm_match

# COMMAND ----------
# Cell 3

%run /Workspace/Users/suchanuch.piriyasatit@lotuss.com/aa-ds-competitor-pricing-analysis/match_freshfood/llm_multivote_ensemble

# COMMAND ----------
# Cell 4

df_candidates = spark.table("dev.sandbox_aa.sample_candidates")

# COMMAND ----------
# Cell 5

%md
### Option 1: Run 1 LLM

# COMMAND ----------
# Cell 6

API_URL = "https://api.cpaxtra.info/v1/standard/inference"
GATEWAY_API_KEY = "llm_gw_PqzEcpC6qJohXAVxTtEFZQWOwRjI4qTy"

models = [
    ("gpt4o", "openai", "gpt-4o"),
]

df_result = run_multiple_llms(
    df_candidates,
    api_url=API_URL,
    api_key=GATEWAY_API_KEY,
    model_configs=models,
    instruction=LOOSE_MATCH_INSTRUCTION,
    n_groups=None,
    k_candidates=10,
    verbose=True,
    checkpoint_every=50,
    base_checkpoint_dir=f'/Workspace/Users/suchanuch.piriyasatit@lotuss.com/Product Mapping/result_files/sample_result_single',
    resume=True,
    debug=False,

)


# COMMAND ----------
# Cell 7

df_result.display()

# COMMAND ----------
# Cell 8

%md
### Option 2: Run multiple LLMs for multivote

# COMMAND ----------
# Cell 9

API_URL = "https://api.cpaxtra.info/v1/standard/inference"
GATEWAY_API_KEY = "llm_gw_PqzEcpC6qJohXAVxTtEFZQWOwRjI4qTy"

models = [
    ("gpt4o", "openai", "gpt-4o"),
    ("llama70b", "together", "meta-llama/Llama-3.3-70B-Instruct-Turbo"),
    ("gemini25", "google", "gemini-2.5-flash"),
]


df_result = run_multiple_llms(
    df_candidates,
    api_url=API_URL,
    api_key=GATEWAY_API_KEY,
    model_configs=models,
    instruction=LOOSE_MATCH_INSTRUCTION,
    n_groups=None,
    k_candidates=10,
    verbose=True,
    checkpoint_every=50,
    base_checkpoint_dir=f'/Workspace/Users/suchanuch.piriyasatit@lotuss.com/Product Mapping/result_files/sample_candidates_2',
    resume=True,
    debug=False,

)


# COMMAND ----------
# Cell 10

df_result.display()

# COMMAND ----------
# Cell 11

models = ["gpt4o", "llama70b", "gemini25"]

df_aligned = combine_model_results_for_ensemble(
    df=df_result,
    model_names=models,
)
df_aligned = df_aligned.withColumn("company_name", F.lit("makro"))
df_aligned = df_aligned.withColumn("competitor_name", F.lit("lotuss"))

df_aligned.display()


# COMMAND ----------
# Cell 12

%md
#### Ensemble models' votes

# COMMAND ----------
# Cell 13

models = ["gpt4o","llama70b","gemini25"]

prior_match = 0.2 # P(has match)
spec = {"gpt4o": 0.8427, "llama70b": 0.9202, "gemini25":0.7940} # P(model predicts null | no-match)
# sens = {"gpt4o": 0.8913, "llama70b": 0.8260, "gemini25":0.9130} # P(model predicts non-null | match)
weights = {"gpt4o": 0.7826, "llama70b": 0.7608, "gemini25":0.8043}    # P(correct | match)

df_final = ensemble_llms_binary(
    df_aligned,
    models=models,
    prior_match=prior_match,
    spec=spec,
    sens=weights, # for binary, use weights for sensitivity -- can change the parameter name later.
)

df_final.display()

# COMMAND ----------
# Cell 14

# df_final.write \
#     .format("delta") \
#     .mode("overwrite") \
#     .option("overwriteSchema", "true") \
#     .saveAsTable("dev.sandbox_aa.sample_vote_result")

