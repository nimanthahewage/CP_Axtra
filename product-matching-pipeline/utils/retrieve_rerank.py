# Converted from Databricks notebook: match_freshfood/retrieve_rerank.python
# Original file: match_freshfood.dbc


# COMMAND ----------
# Cell 1

import os
import faiss
import numpy as np
import pandas as pd
from typing import Optional
from tqdm import tqdm
from pyspark.sql import functions as F


# COMMAND ----------
# Cell 2

def create_faiss_index_from_spark_df(df, embedding_col_name):
    index_pdf = df.toPandas()
    
    if len(index_pdf) == 0:
        print("⚠️ No rows found — returning empty index and dataframe.")
        return index_pdf, None  # No FAISS index

    # turn list-of-floats vectors into a 2D float32 array
    embs = np.vstack(index_pdf[embedding_col_name].values).astype("float32")   # shape: (N, d)
    d = embs.shape[1]

    index = faiss.IndexFlatIP(d)  # IP (dot product) on unit vectors = cosine
    index.add(embs)
    
    return index_pdf, index

# COMMAND ----------
# Cell 3

def retrieve_then_rerank(
    query_text: str,
    rerank_text: str,
    query_embedding,
    search_k: int = 15,             # number of items to retrieve from FAISS
    rerank_k: int = 5,              # number of top reranked results to keep
    candidate_cleaned_col: str = "item_name_cleaned",
    candidate_raw_col: str = "item_name",
    candidate_id_col: str = "item_id",      # column name for unique item id in candidate_df
    ce=None,                        # cross-encoder model (must implement .predict)
    candidate_index=None,           # FAISS index (inner-product or cosine)
    candidate_df=None,              # pandas DataFrame aligned with FAISS index rows
    verbose: bool = True,
):
    """
    Retrieve and rerank candidate items using precomputed embeddings (FAISS IP).

    Parameters
    ----------
    query_text : str
        The text for the query item (e.g., Makro item or competitor item).
    query_embedding : np.ndarray or list[float]
        Precomputed embedding for the query text.
    search_k : int
        Number of candidates to retrieve from FAISS.
    rerank_k : int
        Number of final candidates to keep after reranking.
    candidate_cleaned_col, candidate_raw_col, candidate_id_col : str
        Column names in candidate_df.
    candidate_index : faiss.Index
        FAISS index built on candidate embeddings.
    candidate_df : pandas.DataFrame
        DataFrame aligned with the FAISS index rows.
    ce : model
        Cross-encoder reranker that implements `.predict([(query_text, candidate_text), ...])`.
    verbose : bool
        If True, print retrieval and reranking details.
    """

    assert candidate_index is not None, "FAISS index (candidate_index) must be provided"
    assert candidate_df is not None,   "candidate_df (DataFrame backing the index) must be provided"
    assert ce is not None,             "Cross-encoder (ce) must be provided"

    # --- 1) Prepare query embedding ---
    q_emb = np.asarray(query_embedding, dtype="float32")
    if q_emb.ndim == 1:
        q_emb = q_emb[None, :]  # shape (1, d)

    # --- 2) FAISS search (inner product scores in D) ---
    D, I = candidate_index.search(q_emb, search_k)

    retrieved = []
    for rank, (idx, ip_score) in enumerate(zip(I[0], D[0]), start=1):
        idx = int(idx)
        row = candidate_df.iloc[idx]
        item_id = row[candidate_id_col] if candidate_id_col in row else None
        text = str(row[candidate_cleaned_col])
        raw  = str(row[candidate_raw_col]) if candidate_raw_col in row and row[candidate_raw_col] is not None else None
        retrieved.append({
            "rank": rank,
            "row_idx": idx,
            "item_id": item_id,
            "retrieval_score": float(ip_score),  # inner-product similarity
            "text": text,
            "raw": raw,
        })

    if verbose:
        print(f"Retrieval Query: {query_text}")
        print(f"Rerank Query: {rerank_text}")
        print(f"=== Vector Search (top {search_k}) ===")
        for r in retrieved:
            print(f"{r['rank']:>2}. retr={r['retrieval_score']:.3f} | id={r['item_id']} | {r['text']}")

    # --- 3) Rerank with cross-encoder on raw text (single batch) ---
    pairs = [(rerank_text, r["raw"]) for r in retrieved]
    rerank_scores = ce.predict(pairs)  # Single batch prediction for all pairs

    for r, s in zip(retrieved, rerank_scores):
        r["rerank_score"] = float(s)

    reranked = sorted(retrieved, key=lambda x: x["rerank_score"], reverse=True)[:rerank_k]

    if verbose:
        print(f"\n=== Reranked (top {rerank_k}) ===")
        for i, r in enumerate(reranked, start=1):
            print(f"{i:>2}. rerank={r['rerank_score']:.3f} | retr={r['retrieval_score']:.3f} | id={r['item_id']} | {r['text']} | {r['raw']}")

    return reranked


# COMMAND ----------
# Cell 4

def get_candidate_table(
    df,
    index,
    index_pdf,
    cross_encoder,
    *,
    company_name,                 # our company, e.g. "makro"
    competitor_name,              # e.g. "bigc"
    query_is_our_item: bool,      # True: df = our items; False: df = competitor items
    query_id_col: str,
    query_cleaned_text_col: str,
    query_text_col: str,
    query_embedding_col: str,
    index_id_col: str,
    index_cleaned_text_col: str,
    index_text_col: str,
    search_k: int = 10,
    rerank_k: int = 5,
    verbose: bool = False,
    checkpoint_csv_path: Optional[str] = None,
    checkpoint_every: int = 100,
    resume: bool = True,
):
    """
    Build a Spark DataFrame of candidate matches from FAISS + cross-encoder reranking,
    usable for BOTH directions:

      - Forward:    our items (df) -> competitor items (index)
      - Reverse:    competitor items (df) -> our items (index)

    Output columns:
      - company_name, item_id, product_name,
        competitor_name, competitor_item_id, competitor_product_name,
        retrieval_score, rerank_score, considered_for_llm_matching,
        created_at

    Checkpointing/Resume:
      - Appends rows to CSV at checkpoint_csv_path.
      - On resume=True, loads existing CSV, includes past rows in final DF,
        and skips re-processing any query group already present.
      - Skipping logic uses a stable key:
          (company_name, competitor_name, query_is_our_item, source_query_id)
        where source_query_id is the original query id from `df`.
    """
    spark = df.sparkSession

    # ---------- normalize checkpoint path ----------
    local_cp_path = None
    if checkpoint_csv_path:
        if checkpoint_csv_path.startswith("dbfs:/"):
            local_cp_path = checkpoint_csv_path.replace("dbfs:/", "/dbfs/")
        else:
            local_cp_path = checkpoint_csv_path

        parent_dir = os.path.dirname(local_cp_path)
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir, exist_ok=True)

    results: list[dict] = []
    pending_checkpoint_rows: list[dict] = []
    processed_keys: set[tuple] = set()

    # ---------- helper: flush checkpoint (APPEND) ----------
    def flush_checkpoint():
        nonlocal pending_checkpoint_rows
        if not (local_cp_path and pending_checkpoint_rows):
            return
        cp_df_new = pd.DataFrame(pending_checkpoint_rows)
        write_header = not os.path.exists(local_cp_path)
        cp_df_new.to_csv(local_cp_path, mode="a", header=write_header, index=False)
        if verbose:
            print(f"💾 Checkpoint saved ({len(pending_checkpoint_rows)} rows) -> {local_cp_path}")
        pending_checkpoint_rows = []

    # ---------- resume from existing checkpoint ----------
    existing_rows = []
    if local_cp_path and resume and os.path.exists(local_cp_path):
        if verbose:
            print(f"🔄 Resuming from checkpoint: {local_cp_path}")
        # print(local_cp_path)
        cp_df = pd.read_csv(local_cp_path, dtype={'competitor_item_id': str, 'item_id': str, 'source_query_id':str})
        # print(cp_df.head())

        # include existing rows so final DF has everything
        existing_rows = cp_df.to_dict(orient="records")

        # build processed key set if the needed cols exist
        needed_cols = {"company_name", "competitor_name", "query_is_our_item", "source_query_id"}
        if needed_cols.issubset(set(cp_df.columns)):
            processed_keys = set(
                (
                    str(row["company_name"]),
                    str(row["competitor_name"]),
                    int(row["query_is_our_item"]),
                    str(row["source_query_id"]),
                )
                for _, row in cp_df.iterrows() # TODO: remove .head()
            )
            if verbose:
                print(f"✅ Loaded {len(processed_keys)} processed groups from checkpoint")

    # ---------- iterate queries with batching ----------
    # Configuration
    BATCH_SIZE = 64  # Process 64 source items before reranking (optimal for 32GB RAM)
    
    # Use toLocalIterator for streaming (memory efficient)
    query_iterator = df.select(
        query_id_col,
        query_text_col,
        query_cleaned_text_col,
        query_embedding_col
    ).toLocalIterator()
    
    if verbose:
        print(f"Processing queries with batch size {BATCH_SIZE} (streaming mode)")
    
    # Process in batches using streaming iterator
    batch_queries = []
    batch_count = 0
    
    for q in tqdm(query_iterator, desc="Processing queries"):
        batch_queries.append(q)
        
        # Process when batch is full
        if len(batch_queries) >= BATCH_SIZE:
            batch_count += 1
            
            # Collect all retrieval results for this batch
            batch_retrievals = []
            batch_metadata = []
            
            for query in batch_queries:
                source_query_id = query[query_id_col]
                query_cleaned_text = query[query_cleaned_text_col]
                query_text = query[query_text_col]
                query_emb = query[query_embedding_col]

                key_tuple = (str(company_name), str(competitor_name), int(bool(query_is_our_item)), str(source_query_id))
                if key_tuple in processed_keys:
                    continue

                # FAISS retrieval only
                q_emb = np.asarray(query_emb, dtype="float32")
                if q_emb.ndim == 1:
                    q_emb = q_emb[None, :]
                
                D, I = index.search(q_emb, search_k)
                
                retrieved = []
                for rank, (idx, ip_score) in enumerate(zip(I[0], D[0]), start=1):
                    idx = int(idx)
                    row = index_pdf.iloc[idx]
                    item_id = row[index_id_col] if index_id_col in row else None
                    text = str(row[index_cleaned_text_col])
                    raw = str(row[index_text_col]) if index_text_col in row and row[index_text_col] is not None else None
                    retrieved.append({
                        "rank": rank,
                        "row_idx": idx,
                        "item_id": item_id,
                        "retrieval_score": float(ip_score),
                        "text": text,
                        "raw": raw,
                    })
                
                batch_retrievals.append(retrieved)
                batch_metadata.append({
                    "source_query_id": source_query_id,
                    "query_text": query_text,
                    "query_cleaned_text": query_cleaned_text,
                    "key_tuple": key_tuple
                })
            
            if not batch_retrievals:
                batch_queries = []
                continue
            
            # Batch reranking: collect all pairs from all queries in this batch
            all_pairs = []
            pair_to_query_idx = []
            
            for query_idx, retrieved in enumerate(batch_retrievals):
                query_text = batch_metadata[query_idx]["query_text"]
                for r in retrieved:
                    all_pairs.append((query_text, r["raw"]))
                    pair_to_query_idx.append(query_idx)
            
            # Single batch rerank call for all pairs
            if all_pairs:
                all_rerank_scores = cross_encoder.predict(all_pairs)
                
                # Distribute scores back to queries
                score_idx = 0
                for query_idx, retrieved in enumerate(batch_retrievals):
                    num_pairs = len(retrieved)
                    query_scores = all_rerank_scores[score_idx:score_idx + num_pairs]
                    
                    for r, s in zip(retrieved, query_scores):
                        r["rerank_score"] = float(s)
                    
                    # Sort and take top-k
                    reranked = sorted(retrieved, key=lambda x: x["rerank_score"], reverse=True)[:rerank_k]
                    
                    # Emit rows
                    metadata = batch_metadata[query_idx]
                    source_query_id = metadata["source_query_id"]
                    query_text = metadata["query_text"]
                    
                    for r in reranked:
                        if query_is_our_item:
                            our_item_id = source_query_id
                            our_product_name = query_text
                            comp_item_id = r["item_id"]
                            comp_product_name = r["raw"]
                        else:
                            our_item_id = r["item_id"]
                            our_product_name = r["raw"]
                            comp_item_id = source_query_id
                            comp_product_name = query_text

                        row_dict = {
                            "company_name": company_name,
                            "item_id": our_item_id,
                            "product_name": our_product_name,
                            "competitor_name": competitor_name,
                            "competitor_item_id": comp_item_id,
                            "competitor_product_name": comp_product_name,
                            "retrieval_score": float(r["retrieval_score"]),
                            "rerank_score": float(r["rerank_score"]),
                            "considered_for_llm_matching": 0,
                            "source_query_id": str(source_query_id),
                            "query_is_our_item": int(bool(query_is_our_item)),
                        }

                        results.append(row_dict)
                        pending_checkpoint_rows.append(row_dict)
                    
                    processed_keys.add(metadata["key_tuple"])
                    score_idx += num_pairs
            
            # Checkpoint after each batch
            if local_cp_path:
                flush_checkpoint()
            
            # Reset batch
            batch_queries = []
    
    # Process remaining queries in final partial batch
    if batch_queries:
        batch_retrievals = []
        batch_metadata = []
        
        for query in batch_queries:
            source_query_id = query[query_id_col]
            query_cleaned_text = query[query_cleaned_text_col]
            query_text = query[query_text_col]
            query_emb = query[query_embedding_col]

            key_tuple = (str(company_name), str(competitor_name), int(bool(query_is_our_item)), str(source_query_id))
            if key_tuple in processed_keys:
                continue

            # FAISS retrieval only
            q_emb = np.asarray(query_emb, dtype="float32")
            if q_emb.ndim == 1:
                q_emb = q_emb[None, :]
            
            D, I = index.search(q_emb, search_k)
            
            retrieved = []
            for rank, (idx, ip_score) in enumerate(zip(I[0], D[0]), start=1):
                idx = int(idx)
                row = index_pdf.iloc[idx]
                item_id = row[index_id_col] if index_id_col in row else None
                text = str(row[index_cleaned_text_col])
                raw = str(row[index_text_col]) if index_text_col in row and row[index_text_col] is not None else None
                retrieved.append({
                    "rank": rank,
                    "row_idx": idx,
                    "item_id": item_id,
                    "retrieval_score": float(ip_score),
                    "text": text,
                    "raw": raw,
                })
            
            batch_retrievals.append(retrieved)
            batch_metadata.append({
                "source_query_id": source_query_id,
                "query_text": query_text,
                "query_cleaned_text": query_cleaned_text,
                "key_tuple": key_tuple
            })
        
        if batch_retrievals:
            # Batch reranking: collect all pairs from all queries in this batch
            all_pairs = []
            pair_to_query_idx = []
            
            for query_idx, retrieved in enumerate(batch_retrievals):
                query_text = batch_metadata[query_idx]["query_text"]
                for r in retrieved:
                    all_pairs.append((query_text, r["raw"]))
                    pair_to_query_idx.append(query_idx)
            
            # Single batch rerank call for all pairs
            if all_pairs:
                all_rerank_scores = cross_encoder.predict(all_pairs)
                
                # Distribute scores back to queries
                score_idx = 0
                for query_idx, retrieved in enumerate(batch_retrievals):
                    num_pairs = len(retrieved)
                    query_scores = all_rerank_scores[score_idx:score_idx + num_pairs]
                    
                    for r, s in zip(retrieved, query_scores):
                        r["rerank_score"] = float(s)
                    
                    # Sort and take top-k
                    reranked = sorted(retrieved, key=lambda x: x["rerank_score"], reverse=True)[:rerank_k]
                    
                    # Emit rows
                    metadata = batch_metadata[query_idx]
                    source_query_id = metadata["source_query_id"]
                    query_text = metadata["query_text"]
                    
                    for r in reranked:
                        if query_is_our_item:
                            our_item_id = source_query_id
                            our_product_name = query_text
                            comp_item_id = r["item_id"]
                            comp_product_name = r["raw"]
                        else:
                            our_item_id = r["item_id"]
                            our_product_name = r["raw"]
                            comp_item_id = source_query_id
                            comp_product_name = query_text

                        row_dict = {
                            "company_name": company_name,
                            "item_id": our_item_id,
                            "product_name": our_product_name,
                            "competitor_name": competitor_name,
                            "competitor_item_id": comp_item_id,
                            "competitor_product_name": comp_product_name,
                            "retrieval_score": float(r["retrieval_score"]),
                            "rerank_score": float(r["rerank_score"]),
                            "considered_for_llm_matching": 0,
                            "source_query_id": str(source_query_id),
                            "query_is_our_item": int(bool(query_is_our_item)),
                        }

                        results.append(row_dict)
                        pending_checkpoint_rows.append(row_dict)
                    
                    processed_keys.add(metadata["key_tuple"])
                    score_idx += num_pairs
    
    # final flush
    flush_checkpoint()

    # include previously saved rows in the final DF
    if existing_rows:
        results = existing_rows + results

    # --- build Spark DataFrame ---
    # ensure created_at + schema consistency
    base_cols = [
        "company_name", "item_id", "product_name",
        "competitor_name", "competitor_item_id", "competitor_product_name",
        "retrieval_score", "rerank_score", "considered_for_llm_matching"
    ]
    # keep the resume helper cols in the frame; you can drop them downstream if undesired
    helper_cols = ["source_query_id", "query_is_our_item"]

    # create DF and add created_at
    results_df = spark.createDataFrame(results)
    # backfill missing columns if resuming from older checkpoints without helper cols
    for c in helper_cols:
        if c not in results_df.columns:
            results_df = results_df.withColumn(c, F.lit(None).cast("string"))

    # reorder a bit (main first, then helpers, created_at last)
    select_cols = base_cols
    results_df = results_df.select(*[c for c in select_cols if c in results_df.columns])


    results_df = results_df.withColumn("dp_data_ts", F.current_timestamp())
    results_df = results_df.withColumn("dp_data_dt", F.current_date())
  

    return results_df


# COMMAND ----------
# Cell 5


