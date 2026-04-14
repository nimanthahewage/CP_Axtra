# Converted from Databricks notebook: match_freshfood/llm_remark.python
# Original file: match_freshfood.dbc


# COMMAND ----------
# Cell 1

import json
import requests
import pandas as pd
from tqdm import tqdm
import time
import re
import os
from pyspark.sql import functions as F
from pyspark.sql import SparkSession

# COMMAND ----------
# Cell 2

REMARK_PROMPT  = """
You are verifying matched retail product pairs (Thai/English). Return ONLY JSON with boolean values (0 or 1):
{
      "is_same_brand": 0 or 1,       # 1 if both are the same brand, 0 if have different brand or both have no brand
      "is_same_unit_size": 0 or 1,   # 1 if the product weight/volume per unit is the same e.g ไทย-เดนมาร์ค รสช็อค200MLX6 -> unit size = 200 ml
      "is_same_qty": 0 or 1,         # 1 if the number of items per pack (e.g. x5, x10) is the same (x1 if qty is not specified)
      "is_same_variety": 0 or 1,     # 1 if flavor, model, grade, or cut type are the same
      "is_same_core_product": 0 or 1 # 1 if both represent the same product category or main concept
}
## Rules:
 
**Brand**: Products without brand info = different brand (e.g., fresh produce, meat)
 
**Unit Size**: If unspecified, assume 1 unit (1 kg/pack) unless stated otherwise
 
**Quantity**: ลัง = 12 pack. If not specified, assume x1

**Ignore**: Generic descriptors that don't change identity: "fresh", "premium", "original", "classic", "organic", "natural", "best quality", "from the tree", "homegrown", "new recipe", "extra"
 
**Variety** (0 = different):
- Form/processing: บด/minced ≠ สไลด์/sliced ≠ ชิ้น/cubed
- State: แช่แข็ง/frozen/FZ ≠ สด/fresh
- Preparation: ปอกเปลือก/peeled ≠ ทั้งหัว/whole, คั้นน้ำ/juiced ≠ ผลสด/whole fruit, ตัดแต่ง/cut ≠ raw
- Meat cuts: สามชั้น ≠ สันใน ≠ ซี่โครง
 
**Core Product**: 1 = same base concept (e.g., different sizes/brands of same item). 0 = fundamentally different products (Pepsi ≠ Coca-Cola at core level, but both are cola drinks = 1; Strawberry jam ≠ Strawberry = 0)
 
## Examples:
 
1. ซี่โครงอ่อน กก.ละ | วี อาร์ เฟร็ช ซี่โครงอ่อน 300 ก. *1
   Return {"is_same_brand": 0, "is_same_unit_size": 1, "is_same_qty": 1, "is_same_variety": 1, "is_same_core_product": 1}
 
2. หมูบด 1 กก. | หมูสไลด์ 1 กก.
   Return {"is_same_brand": 0, "is_same_unit_size": 1, "is_same_qty": 1, "is_same_variety": 0, "is_same_core_product": 1}
 
3. หมูสามชั้น แช่แข็ง | หมูสามชั้น สด
   Return {"is_same_brand": 0, "is_same_unit_size": 1, "is_same_qty": 1, "is_same_variety": 0, "is_same_core_product": 1}
 
4. ผักคะน้า 1 กก. | ผักคะน้า ตัดแต่งพร้อมปรุง 500 ก.
   Return {"is_same_brand": 0, "is_same_unit_size": 0, "is_same_qty": 1, "is_same_variety": 0, "is_same_core_product": 1}
 
5. Pepsi 1.5 L Bottle | Coca-Cola 1.5 L Bottle
   Return {"is_same_brand": 0, "is_same_unit_size": 1, "is_same_qty": 1, "is_same_variety": 1, "is_same_core_product": 1}
 
6. Organic Kale 60g x10 | Kale 60g x5
   Return {"is_same_brand": 0, "is_same_unit_size": 1, "is_same_qty": 0, "is_same_variety": 1, "is_same_core_product": 1}
 
7. ไทย-เดนมาร์ค นมยูเอชที รสช็อกโกแลต 200 มล. | ไทย-เดนมาร์ค รสช็อค200MLX6
   Return {"is_same_brand": 1, "is_same_unit_size": 1, "is_same_qty": 0, "is_same_variety": 1, "is_same_core_product": 1}
"""


# COMMAND ----------
# Cell 3

def run_llm_remark(
    pdf: pd.DataFrame,
    api_url: str,
    api_key: str,
    vendor_code: str,
    vendor_model_id: str,
    prompt: str,
    *,
    temperature: float = 0.0,
    top_p: float = 1.0,
    max_tokens: int = 300,
    presence_penalty: float = 0.0,
    frequency_penalty: float = 0.0,
    request_timeout: int = 60,
    sleep_between_requests: float = 0.0,
    n_rows: int | None = None,
    verbose: bool = True,
    checkpoint_path: str | None = None,
    checkpoint_every: int = 200,
    resume: bool = True,
    brand_col: str = None,
    competitor_brand_col: str = None,
    debug_mode: bool = False,
):
    """
    Calls the LLM to evaluate matched product pairs and returns a Spark DataFrame
    with columns (int 0/1 or NULL): is_same_brand, is_same_unit_size, is_same_qty,
    is_same_variety, is_same_core_product, plus exact_match, dp_data_ts, dp_data_dt.

    Checkpointing/Resume:
      - If checkpoint_path is specified, results are appended periodically.
      - If resume=True and checkpoint exists, rows whose key
        (entity_name, item_id, competitor_name, competitor_item_id)
        already appear in the checkpoint are skipped and their stored results reused.
    """

    # ----- helpers -----
    def _strip_json_fences(s: str) -> str:
        s = s.strip()
        s = re.sub(r"^```(?:json)?", "", s, flags=re.IGNORECASE | re.MULTILINE)
        s = re.sub(r"```$", "", s.strip(), flags=re.MULTILINE)
        return s.strip()

    def _coerce_bool01(val):
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return None
        if isinstance(val, bool):
            return 1 if val else 0
        if isinstance(val, (int, float)) and val in (0, 1):
            return int(val)
        if isinstance(val, str):
            v = val.strip().lower()
            if v in {"1", "true"}:
                return 1
            if v in {"0", "false"}:
                return 0
        return None

    def _parse_dict(parsed: dict, key: str):
        try:
            # tolerate different casings
            for k in (key, key.upper(), key.lower()):
                if k in parsed:
                    return _coerce_bool01(parsed.get(k))
            return None
        except Exception:
            return None

    def _parse_llm_json(text: str) -> dict:
        cleaned = _strip_json_fences(text)
        try:
            return json.loads(cleaned)
        except Exception:
            m = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
            if m:
                try:
                    return json.loads(m.group(0))
                except Exception:
                    return {}
            return {}

    def _normalize_path(p: str | None) -> str | None:
        if not p:
            return None
        return p.replace("dbfs:/", "/dbfs/") if p.startswith("dbfs:/") else p

    def _flush_checkpoint(rows: list[dict]):
        nonlocal local_cp_path, pending_rows
        if not (local_cp_path and rows):
            return
        write_header = not os.path.exists(local_cp_path)
        pd.DataFrame(rows).to_csv(local_cp_path, mode="a", header=write_header, index=False, encoding="utf-8")
        if verbose:
            print(f"💾 Checkpoint saved ({len(rows)}) -> {local_cp_path}")
        pending_rows = []

    # ----- prep -----
    spark = SparkSession.builder.getOrCreate()
    if n_rows is not None:
        pdf = pdf.head(n_rows)
        if verbose:
            print(f"[INFO] Limiting to first {n_rows} rows.")

    headers = {"X-API-Key": api_key, "Content-Type": "application/json"}
    sess = requests.Session()

    # collectors for final columns
    same_brand, same_unit_size, same_qty, same_variety, same_core = [], [], [], [], []

    # checkpoint setup
    local_cp_path = _normalize_path(checkpoint_path)
    processed_keys: set[tuple[str, str, str, str]] = set()
    cp_map: dict[tuple[str, str, str, str], tuple[int | None, int | None, int | None, int | None, int | None]] = {}
    pending_rows: list[dict] = []

    # resume: load existing checkpoint
    if local_cp_path and resume and os.path.exists(local_cp_path):
        if verbose:
            print(f"🔄 Resuming from checkpoint: {local_cp_path}")
        cp_df = pd.read_csv(local_cp_path)
        # build processed key set and map of outputs
        required_id_cols = ["entity_name", "item_id", "competitor_name", "competitor_item_id"]
        for col in required_id_cols:
            if col not in cp_df.columns:
                if verbose:
                    print(f"[WARN] Checkpoint missing column '{col}', resume disabled.")
                processed_keys = set()
                cp_map = {}
                break
        else:
            for _, r in cp_df.iterrows():
                key = (
                    str(r["entity_name"]),
                    str(r["item_id"]),
                    str(r["competitor_name"]),
                    str(r["competitor_item_id"]) if not pd.isna(r["competitor_item_id"]) else "None",
                )
                processed_keys.add(key)
                cp_map[key] = (
                    _coerce_bool01(r.get("is_same_brand")),
                    _coerce_bool01(r.get("is_same_unit_size")),
                    _coerce_bool01(r.get("is_same_qty")),
                    _coerce_bool01(r.get("is_same_variety")),
                    _coerce_bool01(r.get("is_same_core_product")),
                )
            if verbose:
                print(f"✅ Loaded {len(processed_keys)} processed rows from checkpoint")

    # iterate rows
    for i, (_, row) in enumerate(tqdm(pdf.iterrows(), total=len(pdf), desc="LLM remarking")):
        entity_name = str(row.get("entity_name"))
        item_id = str(int(row.get("item_id")))
        competitor_name = str(row.get("competitor_name"))
        competitor_item_id = str(int(row.get("competitor_item_id")))
        comp_name = row.get("competitor_product_name")
        product_name = row.get("product_name")
        brand_name = row.get(brand_col)
        competitor_brand_name = row.get(competitor_brand_col)

        comp_id_str = "None" if competitor_item_id is None or (isinstance(competitor_item_id, float) and pd.isna(competitor_item_id)) else str(competitor_item_id)
        key_tuple = (entity_name, item_id, competitor_name, comp_id_str)
        # resume: reuse from checkpoint if present
        if key_tuple in processed_keys:
            b, u, q, v, c = cp_map.get(key_tuple, (None, None, None, None, None))
            if verbose:
                print(f"⏭️ SKIP already processed: {key_tuple}")
            same_brand.append(b); same_unit_size.append(u); same_qty.append(q); same_variety.append(v); same_core.append(c)
            continue

        # if competitor name missing -> None outputs
        if not comp_name or str(comp_name).strip() == "":
            same_brand.append(None); same_unit_size.append(None); same_qty.append(None); same_variety.append(None); same_core.append(None)
            continue

        pn = product_name
        
        if vendor_model_id == 'gpt-5-mini':
          max_token_param = 'max_completion_tokens'
        else:
          max_token_param = 'max_tokens'


        if brand_col and competitor_brand_col:
            input_prompt = f"item 1: {pn} brand {brand_name} \nitem 2: {comp_name} brand {competitor_brand_name}"
        else:
            input_prompt = f"item 1: {pn}\nitem 2: {comp_name}"
        

        payload = {
            "vendor_code": vendor_code,
            "vendor_model_id": vendor_model_id,
            "prompt": input_prompt,
            "system_message": prompt,
            "model_parameters": {
                "temperature": temperature,
                "top_p": top_p,
                max_token_param: max_tokens,
                "presence_penalty": presence_penalty,
                "frequency_penalty": frequency_penalty,
                "n": 1,
            },
            "custom_id": f"remark_{item_id}",
        }

        out_brand = out_unit = out_qty = out_variety = out_core = None

        try:
            resp = sess.post(api_url, json=payload, headers=headers, timeout=request_timeout)
            if resp.status_code == 200:
                result = resp.json()
                if debug_mode:
                  print(result)
                raw_text = (result.get("output", {}).get("text") or result.get("text") or "").strip()
                if not raw_text:
                    if verbose: print(f"[WARN] {item_id}: empty LLM text output")
                    raise ValueError("empty output")

                parsed = _parse_llm_json(raw_text)
                out_brand   = _parse_dict(parsed, "is_same_brand")
                out_unit    = _parse_dict(parsed, "is_same_unit_size")
                out_qty     = _parse_dict(parsed, "is_same_qty")
                out_variety = _parse_dict(parsed, "is_same_variety")
                out_core    = _parse_dict(parsed, "is_same_core_product")

                if verbose:
                    print(f'\nproduct: {pn}, competitor: {comp_name}')
                    print(f"brand: {out_brand}, unit size: {out_unit}, qty: {out_qty}, variety: {out_variety}, core: {out_core}\n---")
            else:
                if verbose:
                    print(f"[WARN] {item_id}: API {resp.status_code} - {resp.text[:200]}")
        except Exception as e:
            if verbose:
                print(f"[ERROR] {item_id}: {e}")

        # append to collectors
        same_brand.append(out_brand); same_unit_size.append(out_unit)
        same_qty.append(out_qty); same_variety.append(out_variety); same_core.append(out_core)

        # queue checkpoint row
        if local_cp_path:
            pending_rows.append({
                "entity_name": entity_name,
                "item_id": item_id,
                "competitor_name": competitor_name,
                "competitor_item_id": None if comp_id_str == "None" else comp_id_str,
                "product_name": product_name,
                "competitor_product_name": comp_name,
                "is_same_brand": out_brand,
                "is_same_unit_size": out_unit,
                "is_same_qty": out_qty,
                "is_same_variety": out_variety,
                "is_same_core_product": out_core,
            })
            if len(pending_rows) >= checkpoint_every:
                _flush_checkpoint(pending_rows)

        if sleep_between_requests > 0:
            time.sleep(sleep_between_requests)

    # final checkpoint flush
    if local_cp_path and pending_rows:
        _flush_checkpoint(pending_rows)

    # attach outputs to pdf
    pdf = pdf.copy()
    pdf["is_same_brand"] = same_brand
    pdf["is_same_unit_size"] = same_unit_size
    pdf["is_same_qty"] = same_qty
    pdf["is_same_variety"] = same_variety
    pdf["is_same_core_product"] = same_core

    # Back to Spark + compute exact_match with null-propagation
    df_out = (
        spark.createDataFrame(pdf)
        .withColumn("is_same_brand", F.col("is_same_brand").cast("int"))
        .withColumn("is_same_unit_size", F.col("is_same_unit_size").cast("int"))
        .withColumn("is_same_qty", F.col("is_same_qty").cast("int"))
        .withColumn("is_same_variety", F.col("is_same_variety").cast("int"))
        .withColumn("is_same_core_product", F.col("is_same_core_product").cast("int"))
    )

    cond_all_ones = (
        (F.col("is_same_brand") == 1) &
        (F.col("is_same_unit_size") == 1) &
        (F.col("is_same_qty") == 1) &
        (F.col("is_same_variety") == 1) &
        (F.col("is_same_core_product") == 1)
    )
    cond_any_zero = (
        (F.col("is_same_brand") == 0) |
        (F.col("is_same_unit_size") == 0) |
        (F.col("is_same_qty") == 0) |
        (F.col("is_same_variety") == 0) |
        (F.col("is_same_core_product") == 0)
    )

    df_out = (
        df_out
        .withColumn("exact_match",
            F.when(cond_all_ones, F.lit(1))
             .when(cond_any_zero, F.lit(0))
             .otherwise(F.lit(None).cast("int"))
        )
        .withColumn("dp_data_ts", F.current_timestamp())
        .withColumn("dp_data_dt", F.current_date())
    )

    return df_out

