# Converted from Databricks notebook: match_freshfood/embedding_utils.python
# Original file: match_freshfood.dbc


# COMMAND ----------
# Cell 1

import pandas as pd
import numpy as np

from pyspark.sql.functions import pandas_udf
from pyspark.sql.types import ArrayType, FloatType

from sentence_transformers import SentenceTransformer


# COMMAND ----------
# Cell 2

# Lazy-load model once per executor
_model = None
def get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer("intfloat/multilingual-e5-small") # 384 dim
        _model.max_seq_length = 256
    return _model

@pandas_udf(ArrayType(FloatType()))
def embed_passage(name: pd.Series) -> pd.Series:
    m = get_model()
    texts = [f"passage: {str(n or '')} " for n in name]
    embs = m.encode(texts, batch_size=128, normalize_embeddings=True, convert_to_numpy=True)
    # return list-of-float32 per row
    return pd.Series([vec.astype(np.float32).tolist() for vec in embs])


# COMMAND ----------
# Cell 3


