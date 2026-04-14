# Converted from Databricks notebook: match_freshfood/example_notebooks/0-clean-and-embed.python
# Original file: match_freshfood.dbc


# COMMAND ----------
# Cell 1

%md
### Option 1: Use pre-calculated embeddings for Makro and Lotus's items stored in table 'dev.t4_aa_items_mapping.stg_item_map_embeddings'

# COMMAND ----------
# Cell 2

%sql
select 
  item_id, item_desc, item_desc_cleaned, item_desc_embedding
from dev.t4_aa_items_mapping.stg_item_map_embeddings where entity_name = 'lotuss' limit 10

# COMMAND ----------
# Cell 3

%sql
select 
  item_id, item_desc, item_desc_cleaned, item_desc_embedding
from dev.t4_aa_items_mapping.stg_item_map_embeddings where entity_name = 'makro' limit 10

# COMMAND ----------
# Cell 4

%md
### Option 2: For new items, clean item description texts and create embeddings.


# COMMAND ----------
# Cell 5

# sample_data = [
#     ("1", "แบรนด์จูเนียร์อัลฟ่าพลัสฟรุ๊ตลาวา42มลX12"),
#     ("2", "โกลด์โรสท์ข้าวโอ๊ตวนิลา 600ก."),
#     ("3", "ดัชชี่โยเกิร์ตรสสตรอเบอรี่135ก."),
# ]


sample_data = [
    ("1", "ARO เกี๊ยวซ่าไก่ 22กรัม*30ชิ้น"),
    ("2", "มิลแลค โกลด์ ครีม 1 ล."),
    ("3", "CP บาโลน่าหมู 200 ก."),
]

columns = ["item_id", "item_desc"]

sample_df = spark.createDataFrame(sample_data, columns)
sample_df.display()


# COMMAND ----------
# Cell 6

%md
#### Clean item description

# COMMAND ----------
# Cell 7

%run /Workspace/Users/suchanuch.piriyasatit@lotuss.com/aa-ds-competitor-pricing-analysis/match_freshfood/clean_utils

# COMMAND ----------
# Cell 8

sample_df = sample_df.withColumn('item_desc_cleaned', clean_name_udf(F.col('item_desc')))
sample_df[['item_desc', 'item_desc_cleaned']].display()

# COMMAND ----------
# Cell 9

%md
### Create embeddings from cleaned item descriptions

# COMMAND ----------
# Cell 10

!pip install sentence-transformers

# COMMAND ----------
# Cell 11

%run /Workspace/Users/suchanuch.piriyasatit@lotuss.com/aa-ds-competitor-pricing-analysis/match_freshfood/embedding_utils

# COMMAND ----------
# Cell 12

sample_df = sample_df.withColumn("item_desc_embedding", embed_passage(F.col("item_desc_cleaned")))
sample_df[['item_desc', 'item_desc_cleaned', 'item_desc_embedding']].display()

# COMMAND ----------
# Cell 13

# sample_df.write \
#     .format("delta") \
#     .mode("overwrite") \
#     .option("overwriteSchema", "true") \
#     .saveAsTable("dev.sandbox_aa.sample_data")

