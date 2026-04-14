# Converted from Databricks notebook: match_freshfood/llm_multivote_ensemble.python
# Original file: match_freshfood.dbc


# COMMAND ----------
# Cell 1

from pyspark.sql import functions as F, Window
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
    One row per (item_cols + competitor_item_id).
    - Single 'competitor_product_name' column (coalesced from models' names).
    - For each model, add '{model}_answer' with 'yes' if that model predicted this competitor for this item,
      otherwise 'no'.

    Expected input df: wide or long with a 'model_name' column listing model predictions
    (one row per model prediction per (item, competitor)), with optional cost for dedup.
    """
    join_keys = list(item_cols) + [competitor_id_col]

    per_model = []
    name_cols = []

    for model in model_names:
        df_m = df.filter(F.col(model_col) == model)

        # Dedup per (item, competitor) for this model
        if dedup_strategy == "min_cost":
            df_m = (
                df_m.groupBy(*join_keys)
                    .agg(
                        F.min(F.col(cost_col)).alias("_min_cost"),
                        F.first(F.col(competitor_name_col), ignorenulls=True).alias(
                            f"{model}__comp_name"
                        ),
                    )
            )
        elif dedup_strategy == "first":
            df_m = (
                df_m.groupBy(*join_keys)
                    .agg(
                        F.first(F.col(cost_col), ignorenulls=True).alias("_first_cost"),
                        F.first(F.col(competitor_name_col), ignorenulls=True).alias(
                            f"{model}__comp_name"
                        ),
                    )
            )
        else:
            raise ValueError("dedup_strategy must be 'min_cost' or 'first'")

        name_cols.append(f"{model}__comp_name")

        # model answered 'yes' for these rows
        df_m = df_m.select(*join_keys, F.lit("yes").alias(f"{model}_vote"), F.col(f"{model}__comp_name"))
        per_model.append(df_m)

    # Full-outer join all model tables on (item_cols + competitor_item_id)
    final_df = reduce(
        lambda left, right: left.join(right, on=join_keys, how="full"),
        per_model
    )

    # Build a single competitor_product_name via coalesce of any model-provided name
    if name_cols:
        final_df = final_df.withColumn(
            competitor_name_col,
            F.coalesce(*[F.col(c) for c in name_cols])
        )

    # Fill missing model answers with 'no'
    for model in model_names:
        final_df = final_df.withColumn(
            f"{model}_vote",
            F.when(F.col(f"{model}_vote").isNull(), F.lit("no")).otherwise(F.col(f"{model}_vote"))
        )

    # Select final columns: keys + single name + per-model answers
    out_cols = join_keys + [competitor_name_col] + [f"{m}_vote" for m in model_names]
    final_df = final_df.select(*out_cols)
    final_df = final_df.filter(F.col('competitor_item_id')!='nan')


    return final_df


# COMMAND ----------
# Cell 2

def ensemble_llms_binary(
    df,
    *,
    models,           # e.g. ["gpt4o","llama70b","gemini25"]
    prior_match,      # prior P(match), e.g. 0.20
    spec,             # dict: P(null | no-match) for each model
    sens,             # dict: P(non-null | match) for each model
    item_col="item_id",
    query_col="product_name",
    comp_id_col="competitor_item_id",
    comp_name_col="competitor_product_name",
    include_posterior=False,   # if True, add posterior_match in (0,1)
):
    """
    Consumes a table shaped like:
      item_id, product_name, competitor_item_id, competitor_product_name,
      gpt4o_answer, llama70b_answer, gemini25_answer, ...

    Each {model}_answer is 'yes' (non-null) or 'no' (null).

    Returns one row per (item, competitor):
      item_id, product_name, competitor_item_id, competitor_product_name,
      logS_yes, logS_no, has_match[, posterior_match]
    """

    # ---- helper: dict → Spark map ----
    def _to_map(d):
        kv = []
        for k, v in d.items():
            kv += [F.lit(k), F.lit(float(v))]
        return F.create_map(*kv)

    SPEC_MAP = _to_map(spec)
    SENS_MAP = _to_map(sens)

    # ---- build long-form array of per-model answers ('yes'/'no') ----
    # Robust to absent columns: default to 'no'
    preds_array = F.array(*[
        F.struct(
            F.lit(m).alias("model"),
            F.lower(
                F.coalesce(F.col(f"{m}_vote").cast("string"), F.lit("no"))
            ).alias("answer")
        )
        for m in models
    ])
    

    df_long = (
        df
        .withColumn("preds", preds_array)
        .withColumn("p", F.explode("preds"))
        .select(
            F.col(item_col).alias("item_id"),
            F.col(query_col).alias("product_name"),
            F.col(comp_id_col).alias("competitor_item_id"),
            F.col(comp_name_col).alias("competitor_product_name"),
            F.col("p.model").alias("model"),
            # 'no' means the model predicted null (no-match); 'yes' means non-null (match)
            (F.col("p.answer") == F.lit("no")).alias("is_null")
        )
    )

    # ---- Bayesian aggregation over models ----
    eps = F.lit(1e-12)
    log_p_match   = F.log(F.lit(float(prior_match)))
    log_p_nomatch = F.log(F.lit(float(1.0 - prior_match)))

    # Contribution if the world is "no-match"
    #   null  -> log(spec_m)
    #   non-null -> log(1 - spec_m)
    contrib_no = F.when(
        F.col("is_null"),
        F.log(F.greatest(SPEC_MAP[F.col("model")], eps))
    ).otherwise(
        F.log(F.greatest(1.0 - SPEC_MAP[F.col("model")], eps))
    )

    # Contribution if the world is "match"
    #   null  -> log(1 - sens_m)
    #   non-null -> log(sens_m)
    contrib_yes = F.when(
        F.col("is_null"),
        F.log(F.greatest(1.0 - SENS_MAP[F.col("model")], eps))
    ).otherwise(
        F.log(F.greatest(SENS_MAP[F.col("model")], eps))
    )

    scores = (
        df_long
        .groupBy("item_id", "product_name", "competitor_item_id", "competitor_product_name")
        .agg(
            (log_p_nomatch + F.sum(contrib_no)).alias("logS_no"),
            (log_p_match   + F.sum(contrib_yes)).alias("logS_yes")
        )
        .withColumn("has_match", F.col("logS_yes") > F.col("logS_no"))
    )

    if include_posterior:
        # posterior P(match | answers) via 2-logit trick for numerical stability
        z = F.col("logS_yes") - F.col("logS_no")
        posterior = 1.0 / (1.0 + F.exp(-z))
        scores = scores.withColumn("posterior_match", posterior)

    return scores


# COMMAND ----------
# Cell 3

def ensemble_llms(
    df,
    *,
    models,           # e.g. ["gpt4o","llama70b","gemini25"]
    prior_match,      # prior P(match), e.g. 0.20
    spec,             # dict: P(null | no-match)
    sens,             # dict: P(non-null | match)
    weights=None,     # dict: P(correct | match) for Stage-2 weighting
    item_col="item_id",
    query_col="product_name",
):
    """
    Returns Spark DF:
        item_id, product_name, competitor_item_id, competitor_product_name
        (can have multiple rows per item_id if there is a tie)
    """
    if weights is None:
        weights = {m: 1.0 for m in models}

    # ---- helper: dict → Spark map ----
    def _to_map(d):
        kv = []
        for k, v in d.items():
            kv += [F.lit(k), F.lit(float(v))]
        return F.create_map(*kv)

    SPEC_MAP = _to_map(spec)
    SENS_MAP = _to_map(sens)
    W_MAP    = _to_map(weights)

    # ---- explode all model predictions ----
    preds_array = F.array(*[
        F.struct(
            F.lit(m).alias("model"),
            F.col(f"{m}_competitor_item_id").cast("string").alias("comp_id"),
            F.col(f"{m}_competitor_product_name").cast("string").alias("comp_name"),
            F.col(f"{m}_competitor_item_id").isNull().alias("is_null")
        )
        for m in models
    ])

    df_long = (
        df
        .withColumn("preds", preds_array)
        .withColumn("p", F.explode("preds"))
        .select(
            F.col("company_name").alias("company_name"),
            F.col("competitor_name").alias("competitor_name"),
            F.col(item_col).alias("item_id"),
            F.col(query_col).alias("product_name"),
            F.col("p.model").alias("model"),
            F.col("p.comp_id").alias("comp_id"),
            F.col("p.comp_name").alias("comp_name"),
            F.col("p.is_null").alias("is_null"),
        )
    )

    # ---- Step 1: Match vs No-match ----
    # Priors: P(match), P(no match)
    eps = F.lit(1e-12)  # prevent log(0)
    log_p_match = F.lit(float(prior_match))
    log_p_nomatch = F.lit(float(1.0 - prior_match))

    # P(LLMs|no-match)
    # if the model predicts null (no match) -> use log P(LLM predicts null∣no-match) = log(specificity)
    # if the model predicts non-null -> use log P(LLM predicts non-null∣no-match) = log(1 − specificity)
    contrib_no = F.when(F.col("is_null"),
                        F.log(F.greatest(SPEC_MAP[F.col("model")], eps))) \
                   .otherwise(F.log(F.greatest(1.0 - SPEC_MAP[F.col("model")], eps)))

    # P(LLMs|has match)
    # if the model predicts null, use log P(null|match) = log (1−sensitivity)
    # if the model predicts non-null -> use log P(non-null∣match) = log(sensitivity)
    contrib_yes = F.when(F.col("is_null"),
                         F.log(F.greatest(1.0 - SENS_MAP[F.col("model")], eps))) \
                    .otherwise(F.log(F.greatest(SENS_MAP[F.col("model")], eps)))
    
    # P(has a match|LLMs) vs P(has no match|LLMs)
    scores = (
        df_long
        .groupBy("company_name", "competitor_name", "item_id", "product_name")
        .agg(
            (F.log(log_p_nomatch) + F.sum(contrib_no)).alias("logS_no"), # P(no match| LLMs' answers)
            (F.log(log_p_match) + F.sum(contrib_yes)).alias("logS_yes"), # P(has a match| LLMs' answers)
        )
        .withColumn("has_match", F.col("logS_yes") > F.col("logS_no")) # P(has a match|LLMs) vs P(has no match|LLMs)
    )

    # ---- Step 2: weighted vote ----
    nonnull = df_long.where(~F.col("is_null") & F.col("comp_id").isNotNull())
    vote_scores = (
        nonnull
        .groupBy("company_name", "competitor_name", "item_id", "product_name", "comp_id")
        .agg(
            F.sum(W_MAP[F.col("model")]).alias("score"),
            F.first("comp_name", ignorenulls=True).alias("any_comp_name")
        )
    )

    # find top score per item and keep all tied items
    top_pick = (
        vote_scores
        .withColumn("max_score", F.max("score").over(
            Window.partitionBy("company_name", "competitor_name", "item_id", "product_name")
        ))
        .where(F.col("score") == F.col("max_score"))
        .select(
            "company_name",
            "competitor_name",
            "item_id",
            "product_name", 
            F.col("comp_id").alias("winner_competitor_item_id"),
            F.col("any_comp_name").alias("winner_competitor_product_name"),
            "score"
        )
    )

    out = (
        scores
        .join(top_pick, on=["company_name", "competitor_name", "item_id", "product_name"], how="left")
        .withColumn(
            "competitor_item_id",
            F.when(F.col("has_match"), F.col("winner_competitor_item_id"))
        )
        .withColumn(
            "competitor_product_name",
            F.when(F.col("has_match"), F.col("winner_competitor_product_name"))
        )
        .select(
            "company_name",
            "competitor_name",
            "item_id",
            "product_name",
            "competitor_item_id",
            "competitor_product_name"
        )
    )

    return out

