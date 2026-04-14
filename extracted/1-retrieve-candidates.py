# Converted from Databricks notebook: match_freshfood/example_notebooks/1-retrieve-candidates.python
# Original file: match_freshfood.dbc


# COMMAND ----------
# Cell 1

import numpy as np
import pandas as pd
import pyspark.sql.functions as F

# COMMAND ----------
# Cell 2

!pip install faiss-cpu

# COMMAND ----------
# Cell 3

%md
### For example, select k = 10 Lotuss candidates for each Makro Item

# COMMAND ----------
# Cell 4

%run /Workspace/Users/suchanuch.piriyasatit@lotuss.com/aa-ds-competitor-pricing-analysis/match_freshfood/retrieve_rerank

# COMMAND ----------
# Cell 5

df_makro = spark.table("dev.sandbox_aa.sample_data")
df_makro.display()

# COMMAND ----------
# Cell 6

df_lotuss = spark.sql("""
select 
  ma.item as item_id,
  ma.item_desc,
  em.item_desc_cleaned,
  em.item_desc_embedding
from dev.t4_aa_items_mapping.item_master_lotuss ma
left join dev.t4_aa_items_mapping.stg_item_map_embeddings em
on ma.item = em.item_id and em.entity_name = 'lotuss'
                      """)
# pdf_lotuss = df_lotuss.toPandas()
df_lotuss.display()

# COMMAND ----------
# Cell 7

%md
#### Create FAISS Index for Lotuss

# COMMAND ----------
# Cell 8

lotuss_pdf, lotuss_index = create_faiss_index_from_spark_df(df_lotuss, 'item_desc_embedding')

# COMMAND ----------
# Cell 9

%md
#### Define cross-encoder reranker of choice

# COMMAND ----------
# Cell 10

from sentence_transformers import CrossEncoder

ce = CrossEncoder("BAAI/bge-reranker-v2-m3")

# COMMAND ----------
# Cell 11

%md
Retrieve and rerank candidates by calling this helper function


# COMMAND ----------
# Cell 12

df_candidates = get_candidate_table(df_makro, 
                    index=lotuss_index, 
                    index_pdf=lotuss_pdf,
                    cross_encoder=ce,
                    company_name='makro', 
                    competitor_name='lotuss',
                    query_is_our_item=True,
                    query_id_col='item_id', 
                    query_cleaned_text_col='item_desc_cleaned',
                    query_text_col= 'item_desc', 
                    query_embedding_col='item_desc_embedding',
                    index_id_col='item_id', 
                    index_cleaned_text_col='item_desc_cleaned',
                    index_text_col='item_desc',
                    search_k=20, # this is the pre-select numner to be reranked, should select more than the final number.
                    rerank_k=10, # this is the final number of candidates we want.
                    verbose=True,
                    checkpoint_csv_path=f'/Workspace/Users/suchanuch.piriyasatit@lotuss.com/Product Mapping/result_files/item_mapping/sample_candidates.csv',
                    checkpoint_every=10,
                    resume=True
                    )


# COMMAND ----------
# Cell 13

df_candidates = df_candidates.withColumnRenamed("company_name", "entity_name")

# COMMAND ----------
# Cell 14

df_candidates.display()

# COMMAND ----------
# Cell 15

# df_candidates.write \
#     .format("delta") \
#     .mode("overwrite") \
#     .option("overwriteSchema", "true") \
#     .saveAsTable("dev.sandbox_aa.sample_candidates")


# COMMAND ----------
# Cell 16


