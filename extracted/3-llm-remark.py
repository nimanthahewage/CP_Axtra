# Converted from Databricks notebook: match_freshfood/example_notebooks/3-llm-remark.python
# Original file: match_freshfood.dbc


# COMMAND ----------
# Cell 1

import numpy as np
import pandas as pd
import pyspark.sql.functions as F

# COMMAND ----------
# Cell 2

# !pip install tqdm

# COMMAND ----------
# Cell 3

%run /Workspace/Users/suchanuch.piriyasatit@lotuss.com/aa-ds-competitor-pricing-analysis/match_freshfood/llm_remark

# COMMAND ----------
# Cell 4

df = spark.table("dev.sandbox_aa.sample_vote_result")
df = df.filter(F.col("has_match") == "true")[['item_id', 'product_name', 'competitor_item_id', 'competitor_product_name']]
display(df)


# COMMAND ----------
# Cell 5

pdf = df.toPandas()

# COMMAND ----------
# Cell 6

API_URL = "https://api.cpaxtra.info/v1/standard/inference"
GATEWAY_API_KEY = "llm_gw_PqzEcpC6qJohXAVxTtEFZQWOwRjI4qTy"
df_result = run_llm_remark(
    pdf,
    api_url=API_URL,
    api_key=GATEWAY_API_KEY,
    vendor_code="openai",
    vendor_model_id="gpt-5-mini",
    prompt=REMARK_PROMPT,
    sleep_between_requests=0,
    temperature=1., # only for remark runs with gpt-5-mini
    n_rows=None,  
    verbose=True,
    checkpoint_path='/Workspace/Users/suchanuch.piriyasatit@lotuss.com/Product Mapping/result_files/sample_remark.csv',
    checkpoint_every=50,
    resume=True,
    debug_mode=False,
)

# COMMAND ----------
# Cell 7

df_result.display()

# COMMAND ----------
# Cell 8


