# Converted from Databricks notebook: match_freshfood/llm_match.python
# Original file: match_freshfood.dbc


# COMMAND ----------
# Cell 1

import json
import time
import re
import os
import requests
import pandas as pd
from pyspark.sql import functions as F
from pyspark.sql.window import Window
from pyspark.sql import SparkSession
from pyspark.sql import DataFrame
from pyspark.sql.types import StructType, StructField, StringType, DoubleType
from typing import List, Optional, Union
from functools import reduce
import datetime
from tqdm import tqdm

# COMMAND ----------
# Cell 2

DEFAULT_INSTRUCTION = """
You are a product matching assistant. Your task is to identify which candidate item (if any) refers to the same real-world product as the given query item.

Each item name is a short retail description that may include brand, product type, weight, size, quantity, or packaging information.
(e.g., “CP Chicken Breast 1kg Pack of 2”, “Makro Fresh Pork Belly Sliced 500g”, "สามชั้นหมูตัดเส้น กก.ละ(ST)").

Your job:
Choose exactly one candidate index (1-5) that best matches the same real product, If none exactly matches, you can select the best one that matches where the item refers to the same core product as the query item, even if there are differences in brand names, pack sizes, or item sizes, else return -1 if none represent the same core product as the query item. 
Output answer index with VERY short reasoning in JSON with keys: match_index (int), reasoning (string).
"""


STRICT_MATCH_INSTRUCTION = """
You are an AI trained for product matching in retail.
You will be given a query item and other items choices.
Your task is to determine all items in the item choices that refer to the same product as the query item consider also  brand names, variety, flavor, pack sizes, or item sizes.
Output ONLY a list of item indices (1-indexed) or an empty list if none matches e.g. [1,2,10] or [].
"""

LOOSE_MATCH_INSTRUCTION = """
You are an AI trained for product matching in retail.
You will be given a query item and ten other items choices.
Your task is to determine all items in the ten items that refer to the same core product as the query item, even if there are differences in brand names, pack sizes, or item sizes. Focus on the actual product type, variant, and key descriptive attributes (e.g., flavor, model, or function).
Output ONLY a list of item indices (1-indexed) or an empty list if none matches e.g. [1,2,10] or [].

Rules:
1. Ignore differences in brand names, pack sizes, or item quantities.
2. Ignore formatting differences, typos, symbols, or punctuation.
3. Ignore general descriptive or complementary words that do not change product meaning 
   (e.g., "fresh", "premium", "from the tree", "original", "classic", "new recipe").
4. Consider two items the same if they represent the same core product (e.g., same flavor, type, or usage).
5. Consider them different if they clearly describe distinct product types, flavors, or functions.
6. The comparison should focus on product identity, not packaging, marketing adjectives, or brand differentiation.
"""


# COMMAND ----------
# Cell 3

def run_llm_matching(
    candidates_df,
    api_url: str,
    api_key: str,
    *,
    vendor_code: str = "openai",
    vendor_model_id: str = "gpt-4o",
    instruction: str = DEFAULT_INSTRUCTION,   
    group_cols: list[str] | None = None,
    query_text_col: str = "product_name",
    comp_id_col: str = "competitor_item_id",
    comp_text_col: str = "comp_product_name",
    rerank_score_col: str = "rerank_score",
    k_candidates: int = 5,
    temperature: float = 0.0,
    top_p: float = 1.0,
    max_tokens: int = 300,
    presence_penalty: float = 0.0,
    frequency_penalty: float = 0.0,
    request_timeout: int = 60,
    sleep_between_requests: float = 0.0,
    verbose: bool = True,
    n_groups: int | None = None,
    # checkpointing
    checkpoint_path: str | None = None,   # e.g. "dbfs:/FileStore/checkpoints/llm_matching.csv"
    checkpoint_every: int = 100,          # rows per checkpoint flush
    resume: bool = True,
    debug: bool = False,
):
    """
    Runs selecting-style entity matching via LLM for each unique query group in candidates_df.

    Checkpointing:
      - If checkpoint_path is provided, results are periodically written to that path.
      - If resume=True and a checkpoint file exists, already-processed groups are skipped.

    OUTPUT LOGIC (DEFAULT_INSTRUCTION):
      - LLM is expected to output a JSON object with:
          {"match_index": int, "reasoning": str}
      - match_index in [1..k_candidates] → we emit one matched row.
      - match_index = -1 or invalid → we emit one 'no match' row with competitor_* = None.

    Returns a Spark DataFrame with columns:
      entity_name, item_id, product_name,
      competitor_name, competitor_item_id, competitor_product_name,
      api_text, cost_usd
    """

    if group_cols is None:
        group_cols = ["entity_name", "item_id", "competitor_name"]

    # normalize checkpoint path to local FS path
    local_cp_path = None
    if checkpoint_path:
        if checkpoint_path.startswith("dbfs:/"):
            local_cp_path = checkpoint_path.replace("dbfs:/", "/dbfs/")
        else:
            local_cp_path = checkpoint_path

        # ensure parent dir exists
        parent_dir = os.path.dirname(local_cp_path)
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir, exist_ok=True)

    # sort + group
    candidates_pdf = candidates_df.orderBy(*group_cols).toPandas()
    grouped = list(candidates_pdf.groupby(group_cols))
    if n_groups is not None:
        grouped = grouped[:n_groups]

    headers = {
        "X-API-Key": api_key,
        "Content-Type": "application/json",
    }

    results: list[dict] = []
    pending_checkpoint_rows: list[dict] = []
    processed_keys: set[tuple] = set()

    # ---------- helper for checkpoint flushing ----------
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
    if local_cp_path and resume and os.path.exists(local_cp_path):
        if verbose:
            print(f"🔄 Resuming from checkpoint: {local_cp_path}")
        cp_df = pd.read_csv(local_cp_path)

        # add existing rows to results so final DF has everything
        existing_rows = cp_df.to_dict(orient="records")
        results.extend(existing_rows)

        # build processed_keys from checkpoint using group_cols where present
        key_cols_for_cp = [c for c in group_cols if c in cp_df.columns]
        if key_cols_for_cp:
            processed_keys = set(
                tuple(str(row[col]) for col in key_cols_for_cp)
                for _, row in cp_df.iterrows()
            )
            if verbose:
                print(f"✅ Loaded {len(processed_keys)} processed groups from checkpoint")

    # ---------- main loop ----------
    for group_idx, (keys, group) in tqdm(enumerate(grouped, start=1)):
        if isinstance(keys, tuple):
            key_dict = dict(zip(group_cols, keys))
        else:
            key_dict = {group_cols[0]: keys}

        entity_name_val = key_dict.get("entity_name")
        competitor_name_val = key_dict.get("competitor_name")
        query_id = key_dict.get("item_id")

        # key tuple (stringified) for resume
        key_tuple = tuple(str(key_dict.get(col)) for col in group_cols)

        if key_tuple in processed_keys:
            if verbose:
                print(f"⏭️ Skipping already-processed group: {key_tuple}")
            continue

        # --- sort and keep top-k ---
        group_sorted = group.sort_values(by=rerank_score_col, ascending=False)
        group_topk = group_sorted.head(k_candidates)

        query_item = str(group_topk[query_text_col].iloc[0])
        comp_items = group_topk[comp_text_col].astype(str).tolist()
        comp_ids = group_topk[comp_id_col].tolist()

        # pad to k
        comp_items += [""] * (k_candidates - len(comp_items))
        comp_ids += [None] * (k_candidates - len(comp_ids))

        prompt = (
            "This is your query item and candidate items.\n"
            f"Query: {query_item}\n"
            "Candidates:\n" +
            "\n".join(f"{i}) {comp_items[i-1]}" for i in range(1, k_candidates + 1))
        )

        # --- build payload ---
        if vendor_code == "google":
            payload = {
                "vendor_code": vendor_code,
                "vendor_model_id": vendor_model_id,
                "prompt": prompt,
                "system_message": instruction,
                "model_parameters": {
                    "temperature": temperature,
                    "topP": top_p,
                    "maxOutputTokens": max_tokens,
                    "presencePenalty": presence_penalty,
                    "frequencyPenalty": frequency_penalty,
                    "thinkingBudget": 0,
                },
                "custom_id": f"query_{query_id}",
            }
            if vendor_model_id == "gemini2.5-pro":
                payload["model_parameters"]["thinkingConfig"] = {
                    "includeThoughts": False,
                    "thinkingBudget": 0,
                }
        else:
            payload = {
                "vendor_code": vendor_code,
                "vendor_model_id": vendor_model_id,
                "prompt": prompt,
                "system_message": instruction,
                "model_parameters": {
                    "temperature": temperature,
                    "top_p": top_p,
                    "max_tokens": max_tokens,
                    "presence_penalty": presence_penalty,
                    "frequency_penalty": frequency_penalty,
                    "n": 1,
                },
                "custom_id": f"query_{query_id}",
            }

        # --- call API ---
        rows_for_group: list[dict] = []

        try:
            resp = requests.post(api_url, json=payload, headers=headers, timeout=request_timeout)
            if resp.status_code == 200:
                result = resp.json()
                if debug:
                    print("------------debug mode-----------")
                    print(f'raw response: {result}')
                text = result.get("text", "")
                if verbose:
                    print(f"\n💰 Cost: ${result.get('cost', {}).get('total_cost_usd', 0):.6f}")
                cost_usd = float(result.get("cost", {}).get("total_cost_usd", 0))

                # clean text (strip ```json fences, etc.)
                text_clean = re.sub(
                    r"^```(?:json)?", "", text.strip(), flags=re.IGNORECASE | re.MULTILINE
                )
                text_clean = re.sub(r"```$", "", text_clean.strip(), flags=re.MULTILINE)
                text_clean = text_clean.strip()

                # 🧠 Single-choice JSON: {"match_index": int, "reasoning": "..."}
                try:
                    parsed = json.loads(text_clean)
                except json.JSONDecodeError:
                    parsed = {"match_index": -1, "reasoning": "invalid JSON returned"}

                match_idx = parsed.get("match_index", -1)
                reasoning = parsed.get("reasoning", "")

                if isinstance(match_idx, int) and 1 <= match_idx <= k_candidates:
                    competitor_item_id = comp_ids[match_idx - 1]
                    competitor_item_name = comp_items[match_idx - 1]
                    if verbose:
                        print(f"✅ [{group_idx}] {query_item} ↔ {competitor_item_name} (#{match_idx})")
                        print('candidates:')
                        for ci in comp_items:
                            print(ci)
                        print(f"💬 Reasoning: {reasoning}")
                else:
                    competitor_item_id = None
                    competitor_item_name = None
                    if verbose:
                        print(f"❌ [{group_idx}] No match found for {query_item}")
                        print('candidates:')
                        for ci in comp_items:
                            print(ci)
                        
                        if reasoning:
                            print(f"💬 Reasoning: {reasoning}")

                rows_for_group.append({
                    "entity_name": entity_name_val,
                    "competitor_name": competitor_name_val,
                    "item_id": str(query_id),
                    "product_name": query_item,
                    "competitor_item_id": str(competitor_item_id) if competitor_item_id else None,
                    "competitor_product_name": str(competitor_item_name) if competitor_item_name else None,
                    "api_text": text,
                    "cost_usd": float(cost_usd),
                })

            else:
                if verbose:
                    print(f"❌ API error for query {query_id}: {resp.status_code}")
                rows_for_group.append({
                    "entity_name": entity_name_val,
                    "competitor_name": competitor_name_val,
                    "item_id": str(query_id),
                    "product_name": query_item,
                    "api_text": resp.text,
                    "competitor_item_id": None,
                    "competitor_product_name": None,
                    "cost_usd": 0.0,
                })

        except Exception as e:
            if verbose:
                print(f"⚠️ Exception for query {query_id}: {e}")
            rows_for_group.append({
                "entity_name": entity_name_val,
                "competitor_name": competitor_name_val,
                "item_id": str(query_id),
                "product_name": query_item,
                "api_text": None,
                "competitor_item_id": None,
                "competitor_product_name": None,
                "cost_usd": 0.0,
            })

        # ---------- collect + checkpoint (row-based) ----------
        results.extend(rows_for_group)
        pending_checkpoint_rows.extend(rows_for_group)
        processed_keys.add(key_tuple)

        if local_cp_path and len(pending_checkpoint_rows) >= checkpoint_every:
            flush_checkpoint()

        if sleep_between_requests > 0:
            time.sleep(sleep_between_requests)

    # final flush
    flush_checkpoint()

    # --- build Spark DataFrame ---
    results_schema = StructType([
        StructField("entity_name", StringType(), True),
        StructField("item_id", StringType(), True),
        StructField("product_name", StringType(), True),
        StructField("competitor_name", StringType(), True),
        StructField("competitor_item_id", StringType(), True),
        StructField("competitor_product_name", StringType(), True),
        StructField("api_text", StringType(), True),
        StructField("cost_usd", DoubleType(), True),
    ])

    spark = SparkSession.builder.getOrCreate()
    results_df = spark.createDataFrame(results, schema=results_schema)

    return results_df



# COMMAND ----------
# Cell 4

def run_llm_matching_multiple_answers(
    candidates_df,
    api_url: str,
    api_key: str,
    *,
    vendor_code: str = "openai",
    vendor_model_id: str = "gpt-4o",
    instruction: str = LOOSE_MATCH_INSTRUCTION,   # <-- default to LOOSE
    group_cols: list[str] | None = None,
    query_text_col: str = "product_name",
    comp_id_col: str = "competitor_item_id",
    comp_text_col: str = "comp_product_name",
    rerank_score_col: str = "rerank_score",
    k_candidates: int = 10,                       # <-- usually 10 for LOOSE
    temperature: float = 0.0,
    top_p: float = 1.0,
    max_tokens: int = 300,
    presence_penalty: float = 0.0,
    frequency_penalty: float = 0.0,
    request_timeout: int = 60,
    sleep_between_requests: float = 0.0,
    verbose: bool = True,
    n_groups: int | None = None,
    # checkpointing
    checkpoint_path: str | None = None,   # e.g. "dbfs:/FileStore/checkpoints/llm_matching_loose.csv"
    checkpoint_every: int = 100,
    resume: bool = True,
    debug: bool = False,
):
    """
    Runs LOOSER, multi-answer entity matching via LLM for each unique query group in candidates_df.

    Expected LLM output (per LOOSE_MATCH_INSTRUCTION):
      - A JSON list of 1-indexed candidate indices, e.g., [1,2,10]
      - Or an empty list [] if no candidates match the same core product.

    OUTPUT LOGIC:
      - For a non-empty list, we emit one row PER SELECTED INDEX.
      - For an empty/invalid output, we emit one 'no match' row with competitor_* = None.

    Returns a Spark DataFrame with columns:
      entity_name, item_id, product_name,
      competitor_name, competitor_item_id, competitor_product_name,
      api_text, cost_usd
    """
    import os, re, json, time, datetime, requests
    import pandas as pd
    from functools import reduce
    from pyspark.sql import SparkSession
    from pyspark.sql.types import StructType, StructField, StringType, DoubleType

    if group_cols is None:
        group_cols = ["entity_name", "item_id", "competitor_name"]

    # normalize checkpoint path to local FS path
    local_cp_path = None
    if checkpoint_path:
        if checkpoint_path.startswith("dbfs:/"):
            local_cp_path = checkpoint_path.replace("dbfs:/", "/dbfs/")
        else:
            local_cp_path = checkpoint_path

        # ensure parent dir exists
        parent_dir = os.path.dirname(local_cp_path)
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir, exist_ok=True)

    # sort + group
    candidates_pdf = candidates_df.orderBy(*group_cols).toPandas()
    grouped = list(candidates_pdf.groupby(group_cols))
    if n_groups is not None:
        grouped = grouped[:n_groups]

    headers = {
        "X-API-Key": api_key,
        "Content-Type": "application/json",
    }

    results: list[dict] = []
    pending_checkpoint_rows: list[dict] = []
    processed_keys: set[tuple] = set()

    # ---------- helper for checkpoint flushing ----------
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
    if local_cp_path and resume and os.path.exists(local_cp_path):
        if verbose:
            print(f"🔄 Resuming from checkpoint: {local_cp_path}")
        cp_df = pd.read_csv(local_cp_path, dtype={'item_id': str, 'competitor_item_id': str})

        # add existing rows to results so final DF has everything
        existing_rows = cp_df.to_dict(orient="records")
        results.extend(existing_rows)

        # build processed_keys from checkpoint using group_cols where present
        key_cols_for_cp = [c for c in group_cols if c in cp_df.columns]
        if key_cols_for_cp and len(cp_df) > 0:
            processed_keys = set(
                tuple(str(row[col]) for col in key_cols_for_cp)
                for _, row in cp_df.drop_duplicates(subset=key_cols_for_cp).iterrows()
            )
            if verbose:
                print(f"✅ Loaded {len(processed_keys)} processed groups from checkpoint")

    # small utility: parse a variety of LLM outputs into a clean list of ints
    def parse_indices(text: str) -> list[int]:
        """
        Accepts:
          - JSON list: [1,2,10]
          - JSON object with keys like 'indices'/'matches'/'match_indices'
          - Fallback: first [] block with comma-separated ints
        Returns a unique, in-order list of valid ints (1..k_candidates).
        """
        # remove ``` fences
        t = re.sub(r"^```(?:json)?", "", text.strip(), flags=re.IGNORECASE | re.MULTILINE)
        t = re.sub(r"```$", "", t.strip(), flags=re.MULTILINE).strip()

        # Try direct JSON
        try:
            j = json.loads(t)
            if isinstance(j, list):
                raw = j
            elif isinstance(j, dict):
                for key in ("indices", "matches", "match_indices"):
                    if key in j and isinstance(j[key], list):
                        raw = j[key]
                        break
                else:
                    raw = []
            else:
                raw = []
        except json.JSONDecodeError:
            # fallback: find the first [...] and extract integers
            m = re.search(r"\[([^\]]*)\]", t)
            if m:
                nums = re.findall(r"\d+", m.group(1))
                raw = [int(x) for x in nums]
            else:
                raw = []

        # normalize: unique, preserve order, in range
        seen = set()
        clean = []
        for x in raw:
            try:
                v = int(x)
                if 1 <= v <= k_candidates and v not in seen:
                    seen.add(v)
                    clean.append(v)
            except Exception:
                continue
        return clean

    # ---------- main loop ----------
    for group_idx, (keys, group) in enumerate(grouped, start=1):
        if isinstance(keys, tuple):
            key_dict = dict(zip(group_cols, keys))
        else:
            key_dict = {group_cols[0]: keys}

        entity_name_val = key_dict.get("entity_name")
        competitor_name_val = key_dict.get("competitor_name")
        query_id = key_dict.get("item_id")

        # key tuple (stringified) for resume
        key_tuple = tuple(str(key_dict.get(col)) for col in group_cols)

        if key_tuple in processed_keys:
            if verbose:
                print(f"⏭️ Skipping already-processed group: {key_tuple}")
            continue

        # --- sort and keep top-k ---
        group_sorted = group.sort_values(by=rerank_score_col, ascending=False)
        group_topk = group_sorted.head(k_candidates)

        query_item = str(group_topk[query_text_col].iloc[0])
        comp_items = group_topk[comp_text_col].astype(str).tolist()
        comp_ids = group_topk[comp_id_col].tolist()

        # pad to k
        comp_items += [""] * (k_candidates - len(comp_items))
        comp_ids += [None] * (k_candidates - len(comp_ids))

        prompt = (
            "This is your query item and candidate items.\n"
            f"Query: {query_item}\n"
            "Candidates:\n" +
            "\n".join(f"{i}) {comp_items[i-1]}" for i in range(1, k_candidates + 1))
        )

        # --- build payload ---
        if vendor_code == "google":
            payload = {
                "vendor_code": vendor_code,
                "vendor_model_id": vendor_model_id,
                "prompt": prompt,
                "system_message": instruction,
                "model_parameters": {
                    "temperature": temperature,
                    "topP": top_p,
                    "maxOutputTokens": max_tokens,
                    "presencePenalty": presence_penalty,
                    "frequencyPenalty": frequency_penalty,
                    "thinkingBudget": 0,
                },
                "custom_id": f"query_{query_id}",
            }
            if vendor_model_id == "gemini2.5-pro":
                payload["model_parameters"]["thinkingConfig"] = {
                    "includeThoughts": False,
                    "thinkingBudget": 0,
                }
        else:
            payload = {
                "vendor_code": vendor_code,
                "vendor_model_id": vendor_model_id,
                "prompt": prompt,
                "system_message": instruction,
                "model_parameters": {
                    "temperature": temperature,
                    "top_p": top_p,
                    "max_tokens": max_tokens,
                    "presence_penalty": presence_penalty,
                    "frequency_penalty": frequency_penalty,
                    "n": 1,
                },
                "custom_id": f"query_{query_id}",
            }

        rows_for_group: list[dict] = []

        try:
            resp = requests.post(api_url, json=payload, headers=headers, timeout=request_timeout)
            if resp.status_code == 200:
                result = resp.json()
                if debug:
                    print("------------debug mode-----------")
                    print(f'raw response: {result}')

                text = result.get("text", "")
                cost_usd = float(result.get("cost", {}).get("total_cost_usd", 0))
                if verbose:
                    print(f"\n💰 Cost: ${cost_usd:.6f}")

                indices = parse_indices(text)

                if indices:
                    if verbose:
                        disp = ", ".join(str(i) for i in indices)
                        print(f"✅ [{group_idx}] Matches for '{query_item}': [{disp}]")
                        for idx in indices:
                            item_name = comp_items[idx - 1]
                            print(f"   → #{idx}: {item_name}")
                        print("candidates:")
                        for ci in comp_items:
                            print(ci)

                    for idx in indices:
                        competitor_item_id = comp_ids[idx - 1]
                        competitor_item_name = comp_items[idx - 1]
                        rows_for_group.append({
                            "entity_name": entity_name_val,
                            "competitor_name": competitor_name_val,
                            "item_id": str(query_id),
                            "product_name": query_item,
                            "competitor_item_id": str(competitor_item_id) if competitor_item_id else None,
                            "competitor_product_name": str(competitor_item_name) if competitor_item_name else None,
                            "api_text": text,
                            "cost_usd": float(cost_usd),
                        })
                else:
                    if verbose:
                        print(f"❌ [{group_idx}] No loose-match for {query_item}")
                        print("candidates:")
                        for ci in comp_items:
                            print(ci)

                    rows_for_group.append({
                        "entity_name": entity_name_val,
                        "competitor_name": competitor_name_val,
                        "item_id": str(query_id),
                        "product_name": query_item,
                        "competitor_item_id": None,
                        "competitor_product_name": None,
                        "api_text": text,
                        "cost_usd": float(cost_usd),
                    })

            else:
                if verbose:
                    print(f"❌ API error for query {query_id}: {resp.status_code}")
                rows_for_group.append({
                    "entity_name": entity_name_val,
                    "competitor_name": competitor_name_val,
                    "item_id": str(query_id),
                    "product_name": query_item,
                    "api_text": resp.text,
                    "competitor_item_id": None,
                    "competitor_product_name": None,
                    "cost_usd": 0.0,
                })

        except Exception as e:
            if verbose:
                print(f"⚠️ Exception for query {query_id}: {e}")
            rows_for_group.append({
                "entity_name": entity_name_val,
                "competitor_name": competitor_name_val,
                "item_id": str(query_id),
                "product_name": query_item,
                "api_text": None,
                "competitor_item_id": None,
                "competitor_product_name": None,
                "cost_usd": 0.0,
            })

        # ---------- collect + checkpoint (row-based) ----------
        results.extend(rows_for_group)
        pending_checkpoint_rows.extend(rows_for_group)
        processed_keys.add(key_tuple)

        if local_cp_path and len(pending_checkpoint_rows) >= checkpoint_every:
            flush_checkpoint()

        if sleep_between_requests > 0:
            time.sleep(sleep_between_requests)

    # final flush
    flush_checkpoint()

    # --- build Spark DataFrame ---
    results_schema = StructType([
        StructField("entity_name", StringType(), True),
        StructField("item_id", StringType(), True),
        StructField("product_name", StringType(), True),
        StructField("competitor_name", StringType(), True),
        StructField("competitor_item_id", StringType(), True),
        StructField("competitor_product_name", StringType(), True),
        StructField("api_text", StringType(), True),
        StructField("cost_usd", DoubleType(), True),
    ])

    spark = SparkSession.builder.getOrCreate()
    results_df = spark.createDataFrame(results, schema=results_schema)
    return results_df


# COMMAND ----------
# Cell 5

def run_multiple_llms(
    candidates_df,
    api_url: str,
    api_key: str,
    model_configs: list[tuple[str, str, str]],  # [(model_name, vendor_code, vendor_model_id), ...]
    *,
    group_cols: list[str] | None = None,
    query_text_col: str = "product_name",
    comp_id_col: str = "competitor_item_id",
    comp_text_col: str = "competitor_product_name",
    rerank_score_col: str = "rerank_score",
    k_candidates: int = 10,               # typically 10 for LOOSE
    temperature: float = 0.0,
    top_p: float = 1.0,
    max_tokens: int = 300,
    presence_penalty: float = 0.0,
    frequency_penalty: float = 0.0,
    request_timeout: int = 60,
    sleep_between_requests: float = 0.0,
    verbose: bool = True,
    n_groups: int | None = None,
    base_checkpoint_dir: str | None = None,
    checkpoint_every: int = 100,
    resume: bool = True,
    instruction: str | None = None,       # defaults to LOOSE if None
    debug: bool = False,
):
    """
    Multi-model runner for *multiple-answer* LLM outputs.

    Behavior:
      - Calls run_llm_matching_multiple_answers for each (model_name, vendor_code, vendor_model_id).
      - Adds a 'model_name' column to each result.
      - Concatenates (union) all models' rows vertically.
      - Output schema (per row, exploded): 
            entity_name, competitor_name, item_id, product_name,
            competitor_item_id, competitor_product_name, api_text, cost_usd, model_name
    """
    import datetime
    from functools import reduce
    from pyspark.sql import functions as F

    # Always use loose instruction by default
    effective_instruction = instruction or LOOSE_MATCH_INSTRUCTION
    spark = candidates_df.sparkSession

    per_model_dfs = []
    for i, (model_name, vendor_code, vendor_model_id) in enumerate(model_configs, start=1):
        start_time = datetime.datetime.now().strftime("%H:%M:%S")
        print(
            f"\n [{i}/{len(model_configs)}] Running model '{model_name}' "
            f"(vendor: {vendor_code}, model_id: {vendor_model_id}) — started at {start_time}"
        )

        ckpt_path = f"{base_checkpoint_dir}/{model_name}_llm_matching_loose.csv" if base_checkpoint_dir else None

        # --- run the multi-answer, exploded inner function ---
        df_res = run_llm_matching_multiple_answers(
            candidates_df,
            api_url=api_url,
            api_key=api_key,
            vendor_code=vendor_code,
            vendor_model_id=vendor_model_id,
            instruction=effective_instruction,
            group_cols=group_cols,
            query_text_col=query_text_col,
            comp_id_col=comp_id_col,
            comp_text_col=comp_text_col,
            rerank_score_col=rerank_score_col,
            k_candidates=k_candidates,
            temperature=temperature,
            top_p=top_p,
            max_tokens=max_tokens,
            presence_penalty=presence_penalty,
            frequency_penalty=frequency_penalty,
            request_timeout=request_timeout,
            sleep_between_requests=sleep_between_requests,
            verbose=verbose,
            n_groups=n_groups,
            checkpoint_path=ckpt_path,
            checkpoint_every=checkpoint_every,
            resume=resume,
            debug=debug,
        )

        # Tag rows by model and select a consistent column order
        df_tagged = (
            df_res
            .withColumn("model_name", F.lit(model_name))
            .select(
                "entity_name",
                "competitor_name",
                "item_id",
                "product_name",
                "competitor_item_id",
                "competitor_product_name",
                "api_text",
                "cost_usd",
                "model_name",
            )
        )
        per_model_dfs.append(df_tagged)

    if not per_model_dfs:
        return spark.createDataFrame([], schema=None)

    # Union all models' results (row-wise). Allow missing columns just in case.
    unified_df = reduce(lambda l, r: l.unionByName(r, allowMissingColumns=True), per_model_dfs)
    return unified_df.orderBy("entity_name", "competitor_name", "item_id", "product_name", "model_name")


# COMMAND ----------
# Cell 6

from pyspark.sql import functions as F
from functools import reduce

def combine_model_results_for_ensemble(
    df,
    model_names,
    item_cols=("item_id", "product_name"),
    competitor_id_col="competitor_item_id",
    competitor_name_col="competitor_product_name",
    cost_col="cost_usd",
    model_col="model_name",
    dedup_strategy="min_cost",  # "min_cost" or "first"
):
    """
    Output grain: one row per (item_cols + competitor_item_id), with model-specific columns filled
    only when that model produced that competitor_item_id for that item.

    If a model doesn't have that competitor for that item => NULL for that model's columns.
    """

    join_keys = list(item_cols) + [competitor_id_col]

    per_model = []
    for model in model_names:
        df_m = df.filter(F.col(model_col) == model)

        # If a model produces the same competitor multiple times for the same item, dedup it
        if dedup_strategy == "min_cost":
            df_m = (
                df_m.groupBy(*join_keys)
                    .agg(
                        F.min(F.col(cost_col)).alias(f"{model}_cost_usd"),
                        F.first(F.col(competitor_name_col), ignorenulls=True).alias(
                            f"{model}_competitor_product_name"
                        ),
                    )
            )
        elif dedup_strategy == "first":
            df_m = (
                df_m.groupBy(*join_keys)
                    .agg(
                        F.first(F.col(cost_col), ignorenulls=True).alias(f"{model}_cost_usd"),
                        F.first(F.col(competitor_name_col), ignorenulls=True).alias(
                            f"{model}_competitor_product_name"
                        ),
                    )
            )
        else:
            raise ValueError("dedup_strategy must be 'min_cost' or 'first'")

    
        df_m = df_m.withColumn(f"{model}_competitor_item_id", F.col(competitor_id_col))

        per_model.append(df_m)

    # Full-outer join all model tables on (item_cols + competitor_item_id)
    final_df = reduce(
        lambda left, right: left.join(right, on=join_keys, how="full"),
        per_model
    )

    return final_df


# COMMAND ----------
# Cell 7


