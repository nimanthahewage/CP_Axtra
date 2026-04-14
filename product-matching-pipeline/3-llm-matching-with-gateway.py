# Databricks notebook source
# MAGIC %md
# MAGIC # 3. LLM Matching with AI Gateway - Product Matching Pipeline
# MAGIC 
# MAGIC **Purpose:** Use AI Gateway to perform LLM-based product matching with guardrails and enhanced logging
# MAGIC 
# MAGIC ## What This Notebook Does:
# MAGIC 1. Load retrieved candidates from previous step
# MAGIC 2. For each source item, ask LLM to select best matching competitor product
# MAGIC 3. Apply guardrails (PII detection, token limits, cost control)
# MAGIC 4. Log all requests to unified inference table (24-field schema)
# MAGIC 5. Save matching results to Delta table
# MAGIC 
# MAGIC ## AI Gateway Integration (Workstream 1):
# MAGIC - Claude Haiku 4.5 (PRIMARY) - Fast + Thai + Cost-effective
# MAGIC - Llama 3.3 70B (BACKUP) - Ultra-low cost alternative
# MAGIC - Claude Sonnet 4.5 (REFERENCE) - Highest accuracy for validation
# MAGIC 
# MAGIC ## Dependencies:
# MAGIC - `0-setup-and-config` - AI Gateway configuration + guardrails
# MAGIC - `2-retrieve-candidates` - Must run first to get candidates

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Setup

# COMMAND ----------

# Run configuration notebook (includes AI Gateway + guardrails)
%run ./0-setup-and-config

# COMMAND ----------

import time
import json
import re
from tqdm import tqdm

# Define parse_json_response function (backup if %run didn't load it)
def parse_json_response(content):
    """
    Robust JSON parser for LLM responses
    Returns: (matched_id, confidence, reason, parse_success)
    """
    if not content or not isinstance(content, str):
        return None, None, "Empty response", False
    
    content = content.strip()
    
    # Remove markdown code blocks
    if content.startswith('```json'):
        content = content[7:]
    elif content.startswith('```'):
        content = content[3:]
    
    if content.endswith('```'):
        content = content[:-3]
    
    content = content.strip()
    
    # Try to parse JSON
    try:
        parsed = json.loads(content)
        matched_id = parsed.get("matched_id")
        confidence = parsed.get("confidence")
        reason = parsed.get("reason", "No reason provided")
        return matched_id, confidence, reason, True
    except json.JSONDecodeError:
        # Try to extract from partial JSON
        try:
            # Look for matched_id pattern
            id_match = re.search(r'"matched_id":\s*"([^"]+)"', content)
            conf_match = re.search(r'"confidence":\s*([\d.]+)', content)
            
            matched_id = id_match.group(1) if id_match else None
            confidence = float(conf_match.group(1)) if conf_match else None
            
            if matched_id or confidence:
                return matched_id, confidence, "Partial parse", False
        except:
            pass
        
        return None, None, f"Parse error: {content[:100]}", False

print("Setup complete - AI Gateway ready for LLM matching")
print(f"  Default endpoint: {ENDPOINTS_CONFIG[DEFAULT_ENDPOINT]['display']}")
print(f"  Guardrails: Enabled (PII, token limits, cost control)")
print(f"  Inference logging: {OUTPUT_TABLES['inference_log']}")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1.1 Setup MLflow Experiment

# COMMAND ----------

import mlflow
from mlflow.tracking import MlflowClient
from datetime import datetime
import pandas as pd

# Enable MLflow Tracing for GenAI
mlflow.langchain.autolog()
mlflow.openai.autolog()

# Set experiment (use shared experiment accessible by cluster service principal)
EXPERIMENT_ID = "670088752985742"
EXPERIMENT_NAME = "/Shared/product_matching_llm_experiments"

# Use shared experiment to avoid permission issues with cluster service principals
mlflow.set_experiment(experiment_id=EXPERIMENT_ID)

print("✓ MLflow experiment configured for LLM matching")
print(f"  Experiment: {EXPERIMENT_NAME}")
print(f"  ID: {EXPERIMENT_ID}")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Load Candidates

# COMMAND ----------

# Load candidates from previous step
df_candidates = spark.table(OUTPUT_TABLES['candidates'])
print(f"Candidates loaded: {df_candidates.count():,} candidate pairs")

# Group candidates by source item
df_items_with_candidates = (df_candidates
    .groupBy("item_id", "product_name")
    .agg(
        F.count("*").alias("candidate_count"),
        F.collect_list(
            F.struct(
                F.col("competitor_item_id").alias("id"),
                F.col("competitor_product_name").alias("name"),
                F.col("rerank_score").alias("score")
            )
        ).alias("candidates")
    )
    .orderBy("item_id")
)

print(f"Source items with candidates: {df_items_with_candidates.count():,}")
df_items_with_candidates.display()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Define Matching Prompt Template

# COMMAND ----------

def create_matching_prompt(item_name, candidates):
    """
    Create standardized product matching prompt for AI Gateway
    
    Returns: messages list for LLM API
    """
    
    system_instruction = """You are a product matching assistant for Thai retail products. 
Given a source product and a list of candidate products, determine which candidate is the best match.

Consider:
- Product name similarity (Thai language)
- Size/quantity matching
- Category alignment

Return ONLY a JSON object with this exact format:
{
    "matched_id": "candidate_id or null if no good match",
    "confidence": 0.95,
    "reason": "brief explanation why this is the best match"
}

If no good match exists (confidence < 0.7), return matched_id as null."""

    # Format candidates as JSON
    candidates_json = []
    for c in candidates:
        # Handle Spark Row objects (use attribute access, not .get())
        score = c["score"] if "score" in c else 0.0
        candidates_json.append({
            "id": c["id"],
            "name": c["name"],
            "score": float(score) if score is not None else 0.0
        })
    
    user_message = f"""Source Product (Makro): {item_name}

Candidate Products (Lotuss):
{json.dumps(candidates_json, indent=2, ensure_ascii=False)}

Which candidate is the best match? Return only JSON."""

    return [
        {"role": "system", "content": system_instruction},
        {"role": "user", "content": user_message}
    ]

print("✅ Matching prompt template loaded")
print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Run LLM Matching with AI Gateway
# MAGIC 
# MAGIC **Process:**
# MAGIC 1. For each source item:
# MAGIC    - Build prompt with candidates
# MAGIC    - Validate guardrails (PII, length, token limits)
# MAGIC    - Send to AI Gateway endpoint
# MAGIC    - Parse JSON response
# MAGIC    - Log to inference table (24 fields)
# MAGIC 2. Save results to matching results table

# COMMAND ----------

# Configuration
ENDPOINT_KEY = DEFAULT_ENDPOINT  # "claude_haiku" by default
ENDPOINT_CONFIG = ENDPOINTS_CONFIG[ENDPOINT_KEY]
ENDPOINT_NAME = ENDPOINT_CONFIG["name"]

# Collect test items (limit for testing, remove .limit() for full run)
test_items = df_items_with_candidates.limit(10).collect()  # Start with 10 items for testing

print(f"LLM Matching Configuration:")
print(f"  Endpoint: {ENDPOINT_CONFIG['display']}")
print(f"  Model: {ENDPOINT_NAME}")
print(f"  Temperature: {ENDPOINT_CONFIG['temperature']}")
print(f"  Max tokens: {ENDPOINT_CONFIG['max_tokens']}")
print(f"  Items to process: {len(test_items)}")
print()

# Start MLflow run for LLM matching experiment
run_name = f"llm_matching_{ENDPOINT_KEY}_{datetime.now().strftime('%Y%m%d_%H%M')}"

mlflow_run = mlflow.start_run(run_name=run_name)
run_id = mlflow_run.info.run_id

# Log LLM configuration parameters
mlflow.log_params({
    "llm_endpoint": ENDPOINT_NAME,
    "llm_model": ENDPOINT_CONFIG['display'],
    "llm_provider": ENDPOINT_KEY.replace('_', ' ').title(),
    "temperature": ENDPOINT_CONFIG['temperature'],
    "max_tokens": ENDPOINT_CONFIG['max_tokens'],
    "top_p": ENDPOINT_CONFIG.get('top_p', 1.0),
    "items_to_process": len(test_items),
    "guardrails_enabled": True,
    "pii_detection": True,
    "cost_control": True,
    "candidate_source_table": OUTPUT_TABLES['candidates'],
    "output_table": OUTPUT_TABLES['llm_matches'],
    "inference_log_table": OUTPUT_TABLES['inference_log']
})

print(f"✓ MLflow run started: {run_id}")
print()

# COMMAND ----------

# Run matching
print("=" * 70)
print("STARTING LLM MATCHING")
print("=" * 70)
print()

matching_results = []

# Metrics collection for MLflow
latencies = []
confidences = []
guardrail_blocks = 0
parse_failures = 0
errors = 0
start_time_total = time.time()

# Evaluation data collection for GenAI metrics
eval_data = []  # Store inputs/outputs for mlflow.evaluate()

for idx, item_row in enumerate(test_items, 1):
    item_id = item_row["item_id"]
    item_name = item_row["product_name"]
    candidates = item_row["candidates"]
    candidate_count = len(candidates)
    
    print(f"[{idx}/{len(test_items)}] Processing: {item_name}")
    print(f"  Candidates: {candidate_count}")
    
    try:
        # 1. Create prompt
        messages = create_matching_prompt(item_name, candidates)
        
        # 2. Validate guardrails
        is_valid, error_msg = validate_guardrails(
            messages, 
            candidates=candidates,
            max_tokens=ENDPOINT_CONFIG['max_tokens']
        )
        
        if not is_valid:
            print(f"  ❌ BLOCKED by guardrails: {error_msg}")
            guardrail_blocks += 1
            
            # Log blocked request
            log_inference_request(
                endpoint_name=ENDPOINT_NAME,
                request_data={"messages": messages},
                response_data=None,
                start_time=time.time(),
                end_time=time.time(),
                status_code=400,
                error_msg=f"Guardrail: {error_msg}",
                source_item_id=item_id,
                source_item_name=item_name,
                candidate_count=candidate_count,
                model_name=ENDPOINT_CONFIG['display'],
                guardrail_triggered=error_msg,
                spark_session=spark
            )
            
            matching_results.append({
                "item_id": item_id,
                "item_name": item_name,
                "matched_id": None,
                "confidence": None,
                "reason": f"Blocked: {error_msg}",
                "status": "blocked",
                "latency_ms": None,
                "endpoint": ENDPOINT_NAME
            })
            continue
        
        # 3. Send to AI Gateway with MLflow Tracing
        request_data = {
            "messages": messages,
            "temperature": ENDPOINT_CONFIG['temperature'],
            "max_tokens": ENDPOINT_CONFIG['max_tokens']
        }
        
        start_time = time.time()
        
        # Enable tracing for this LLM call
        with mlflow.start_span(name="llm_product_matching") as span:
            span.set_inputs({
                "item_id": item_id,
                "item_name": item_name,
                "candidate_count": candidate_count,
                "model": ENDPOINT_NAME,
                "temperature": ENDPOINT_CONFIG['temperature']
            })
            
            response = client.predict(endpoint=ENDPOINT_NAME, inputs=request_data)
            
            span.set_outputs({
                "response": response,
                "status": "success"
            })
        
        end_time = time.time()
        
        latency_ms = int((end_time - start_time) * 1000)
        latencies.append(latency_ms)
        print(f"  ✓ Response received ({latency_ms}ms)")
        
        # 4. Parse response
        content = response.get('choices', [{}])[0].get('message', {}).get('content', '')
        matched_id, confidence, reason, parse_success = parse_json_response(content)
        
        if parse_success:
            print(f"  ✓ Matched: {matched_id} (confidence: {confidence})")
            if confidence is not None:
                confidences.append(confidence)
        else:
            print(f"  ⚠️  Parse failed: {reason[:50]}")
            parse_failures += 1
        
        # 5. Log to inference table
        log_inference_request(
            endpoint_name=ENDPOINT_NAME,
            request_data=request_data,
            response_data=response,
            start_time=start_time,
            end_time=end_time,
            status_code=200,
            source_item_id=item_id,
            source_item_name=item_name,
            matched_product_id=matched_id,
            match_confidence=confidence,
            candidate_count=candidate_count,
            model_name=ENDPOINT_CONFIG['display'],
            spark_session=spark
        )
        
        # 6. Store result
        matching_results.append({
            "item_id": item_id,
            "item_name": item_name,
            "matched_id": matched_id,
            "confidence": confidence,
            "reason": reason,
            "status": "success" if parse_success else "parse_failed",
            "latency_ms": latency_ms,
            "endpoint": ENDPOINT_NAME
        })
        
        # Collect for GenAI evaluation
        eval_data.append({
            "inputs": item_name,
            "ground_truth": None,  # Add if available
            "predictions": matched_id,
            "context": json.dumps([{"id": c["id"], "name": c["name"]} for c in candidates[:3]]),
            "confidence": confidence,
            "latency_ms": latency_ms
        })
        
    except Exception as e:
        error_msg = str(e)
        print(f"  ❌ ERROR: {error_msg}")
        errors += 1
        
        # Log error
        log_inference_request(
            endpoint_name=ENDPOINT_NAME,
            request_data=request_data if 'request_data' in locals() else None,
            response_data=None,
            start_time=start_time if 'start_time' in locals() else time.time(),
            end_time=time.time(),
            status_code=500,
            error_msg=error_msg,
            source_item_id=item_id,
            source_item_name=item_name,
            candidate_count=candidate_count,
            model_name=ENDPOINT_CONFIG['display'],
            spark_session=spark
        )
        
        matching_results.append({
            "item_id": item_id,
            "item_name": item_name,
            "matched_id": None,
            "confidence": None,
            "reason": f"Error: {error_msg}",
            "status": "error",
            "latency_ms": None,
            "endpoint": ENDPOINT_NAME
        })
    
    # Small delay to avoid rate limiting
    time.sleep(0.5)
    print()

elapsed_time_total = time.time() - start_time_total

print("=" * 70)
print("LLM MATCHING COMPLETE")
print("=" * 70)
print()

# Log metrics to MLflow
import numpy as np

# Enhanced metrics with GenAI-specific KPIs
high_conf_matches = [c for c in confidences if c >= 0.8] if confidences else []
low_conf_matches = [c for c in confidences if c < 0.5] if confidences else []
no_matches = [r for r in matching_results if r['matched_id'] is None]
successful_matches = [r for r in matching_results if r['matched_id'] is not None]

mlflow.log_metrics({
    # Existing metrics
    "total_items_processed": len(test_items),
    "total_runtime_seconds": elapsed_time_total,
    "guardrail_blocks": guardrail_blocks,
    "parse_failures": parse_failures,
    "errors": errors,
    "avg_latency_ms": np.mean(latencies) if latencies else 0,
    "median_latency_ms": np.median(latencies) if latencies else 0,
    "min_latency_ms": np.min(latencies) if latencies else 0,
    "max_latency_ms": np.max(latencies) if latencies else 0,
    "avg_confidence": np.mean(confidences) if confidences else 0,
    "median_confidence": np.median(confidences) if confidences else 0,
    "min_confidence": np.min(confidences) if confidences else 0,
    "max_confidence": np.max(confidences) if confidences else 0,
    
    # NEW: GenAI Match Quality Metrics
    "high_confidence_rate_percent": len(high_conf_matches) / len(confidences) * 100 if confidences else 0,
    "high_confidence_count": len(high_conf_matches),
    "low_confidence_rate_percent": len(low_conf_matches) / len(confidences) * 100 if confidences else 0,
    "no_match_rate_percent": len(no_matches) / len(matching_results) * 100 if matching_results else 0,
    "match_found_rate_percent": len(successful_matches) / len(matching_results) * 100 if matching_results else 0,
    
    # NEW: Confidence Distribution
    "confidence_q1": np.percentile(confidences, 25) if confidences else 0,
    "confidence_q3": np.percentile(confidences, 75) if confidences else 0,
    "confidence_std": np.std(confidences) if confidences else 0,
    
    # NEW: Latency Percentiles
    "latency_p95_ms": np.percentile(latencies, 95) if latencies else 0,
    "latency_p99_ms": np.percentile(latencies, 99) if latencies else 0,
    "latency_std_ms": np.std(latencies) if latencies else 0,
})

print(f"✓ Enhanced metrics logged with GenAI-specific KPIs")
print()

print(f"✓ Metrics logged to MLflow run: {run_id}")
print()

# Run GenAI Evaluation (if we have evaluation data)
if eval_data and len(eval_data) > 0:
    try:
        print("Running MLflow GenAI Evaluation...")
        
        # Convert to DataFrame for mlflow.evaluate()
        eval_df = pd.DataFrame(eval_data)
        
        # Define GenAI evaluation metrics
        from mlflow.metrics.genai import answer_relevance, faithfulness
        
        # Run evaluation
        eval_results = mlflow.evaluate(
            data=eval_df,
            model_type="question-answering",
            evaluators="default",
            extra_metrics=[
                answer_relevance(model=f"endpoints:/{ENDPOINT_NAME}"),
                faithfulness(model=f"endpoints:/{ENDPOINT_NAME}")
            ],
        )
        
        print(f"✓ GenAI evaluation complete")
        print(f"  Metrics: {eval_results.metrics}")
        
    except Exception as eval_error:
        print(f"⚠️  GenAI evaluation skipped: {str(eval_error)}")
        print("  (Evaluation requires ground truth data or custom metrics)")

print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Results Analysis

# COMMAND ----------

# Convert results to DataFrame with explicit schema
from pyspark.sql.types import StructType, StructField, StringType, DoubleType, IntegerType

results_schema = StructType([
    StructField("item_id", StringType(), True),
    StructField("item_name", StringType(), True),
    StructField("matched_id", StringType(), True),
    StructField("confidence", DoubleType(), True),
    StructField("reason", StringType(), True),
    StructField("status", StringType(), True),
    StructField("latency_ms", IntegerType(), True),
    StructField("endpoint", StringType(), True)
])

df_results = spark.createDataFrame(matching_results, schema=results_schema)

print("MATCHING RESULTS SUMMARY")
print("=" * 70)

# Status counts
print("Status breakdown:")
df_results.groupBy("status").count().orderBy("count", ascending=False).show()

# Success rate
total = df_results.count()
success_count = df_results.filter(F.col("status") == "success").count()
blocked_count = df_results.filter(F.col("status") == "blocked").count()
parse_failed_count = df_results.filter(F.col("status") == "parse_failed").count()
error_count = df_results.filter(F.col("status") == "error").count()

success_rate = (success_count / total * 100) if total > 0 else 0

print(f"Total items: {total}")
print(f"Successful matches: {success_count}")
print(f"Success rate: {success_rate:.1f}%")
print()

# Confidence distribution
print("Confidence distribution (successful matches):")
df_results.filter(F.col("confidence").isNotNull()).select("confidence").summary().show()

# Log quality metrics to MLflow
mlflow.log_metrics({
    "success_count": success_count,
    "success_rate_percent": success_rate,
    "blocked_count": blocked_count,
    "parse_failed_count": parse_failed_count,
    "error_count": error_count,
    "blocked_rate_percent": (blocked_count / total * 100) if total > 0 else 0,
    "parse_failure_rate_percent": (parse_failed_count / total * 100) if total > 0 else 0,
    "error_rate_percent": (error_count / total * 100) if total > 0 else 0
})

print("=" * 70)

# COMMAND ----------

# Show detailed results
print("Detailed matching results:")
df_results.select("item_name", "matched_id", "confidence", "status", "reason").show(truncate=False)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. Save Results to Delta Table

# COMMAND ----------

# Add timestamp
df_results_final = df_results.withColumn("matching_timestamp", F.current_timestamp())

# Save to LLM matches table
df_results_final.write.mode("overwrite").saveAsTable(OUTPUT_TABLES['llm_matches'])

print(f"✅ Matching results saved to {OUTPUT_TABLES['llm_matches']}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 7. Check Inference Logs

# COMMAND ----------

# Query inference logs for this run
df_inference_logs = spark.table(OUTPUT_TABLES['inference_log'])

print("INFERENCE LOGS VERIFICATION")
print("=" * 70)
print(f"Total logged requests: {df_inference_logs.count():,}")
print()

# Show recent logs
print("Recent inference logs:")
(df_inference_logs
    .orderBy(F.desc("timestamp_ms"))
    .select(
        "endpoint_name", "source_item_name", "matched_product_id", 
        "match_confidence", "match_status", "execution_time_ms", "estimated_cost_usd"
    )
    .show(10, truncate=False)
)

# Cost summary with enhanced metrics
total_cost = df_inference_logs.agg(F.sum("estimated_cost_usd")).collect()[0][0] or 0
total_tokens = df_inference_logs.agg(F.sum("total_tokens")).collect()[0][0] or 0
avg_cost_per_item = total_cost / len(test_items) if len(test_items) > 0 else 0

# Calculate successful match cost
successful_match_count = df_results.filter(F.col("matched_id").isNotNull()).count()
cost_per_successful_match = total_cost / successful_match_count if successful_match_count > 0 else 0

print(f"Total cost: ${total_cost:.6f}")
print(f"Total tokens: {total_tokens:,}")
print(f"Avg cost per item: ${avg_cost_per_item:.6f}")
print(f"Cost per successful match: ${cost_per_successful_match:.6f}")
print()

# Log enhanced cost metrics to MLflow
mlflow.log_metrics({
    "total_cost_usd": total_cost,
    "total_tokens": float(total_tokens),
    "avg_cost_per_item_usd": avg_cost_per_item,
    "cost_per_1000_items_usd": avg_cost_per_item * 1000,
    "cost_per_100k_items_usd": avg_cost_per_item * 100000,
    "cost_per_successful_match_usd": cost_per_successful_match,
    "avg_tokens_per_item": float(total_tokens) / len(test_items) if len(test_items) > 0 else 0,
    "tokens_per_dollar": float(total_tokens) / total_cost if total_cost > 0 else 0,
})

# Add tags for easy filtering
mlflow.set_tags({
    "stage": "testing",  # or "production"
    "model_provider": ENDPOINT_KEY,
    "guardrails": "enabled",
    "data_source": "makro_lotuss"
})

# End MLflow run
mlflow.end_run()

print("=" * 70)
print("✅ LLM matching complete with AI Gateway + guardrails")
print(f"✅ MLflow run logged: {run_id}")
print("=" * 70)
