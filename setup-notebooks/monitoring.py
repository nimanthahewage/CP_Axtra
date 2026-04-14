# Databricks notebook source
# MAGIC %md
# MAGIC # AI Gateway Monitoring for Product Matching
# MAGIC 
# MAGIC This notebook provides monitoring utilities to track:
# MAGIC - Job-level metrics (batch summary)
# MAGIC - Cost tracking per model
# MAGIC - Performance metrics (latency, errors)
# MAGIC - Match quality metrics
# MAGIC 
# MAGIC **Usage:**
# MAGIC ```python
# MAGIC %run /Workspace/ai-gateway-product-matching/monitoring
# MAGIC 
# MAGIC # Initialize monitor
# MAGIC monitor = GatewayMonitor(job_id="match_freshfood_2026-01-19", job_name="Makro vs Lotus Fresh Food")
# MAGIC 
# MAGIC # Log requests as you make them
# MAGIC monitor.log_request(model="gpt4o", tokens={"prompt_tokens": 150, "completion_tokens": 30}, 
# MAGIC                     cost=0.0024, latency_ms=1250)
# MAGIC 
# MAGIC # Log match results
# MAGIC monitor.log_match(has_match=True)
# MAGIC 
# MAGIC # Save metrics at end of job
# MAGIC monitor.save_metrics()
# MAGIC ```

# COMMAND ----------

# MAGIC %md
# MAGIC ## Import Required Libraries

# COMMAND ----------

import time
import json
from datetime import datetime
from typing import Dict, Any, List, Optional
from pyspark.sql import SparkSession
from pyspark.sql.types import *
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Model Pricing Configuration

# COMMAND ----------

# Pricing per 1M tokens (as of Jan 2026)
# Update these based on actual pricing from FMAPI gateway
MODEL_PRICING = {
    "gpt4o": {
        "input": 2.50,   # $ per 1M input tokens
        "output": 10.00  # $ per 1M output tokens
    },
    "llama70b": {
        "input": 0.88,   # $ per 1M input tokens
        "output": 0.88   # $ per 1M output tokens
    },
    "gemini25": {
        "input": 0.075,  # $ per 1M input tokens (flash is very cheap)
        "output": 0.30   # $ per 1M output tokens
    }
}

def calculate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """
    Calculate cost for a single request based on token usage.
    
    Args:
        model: Model name (gpt4o, llama70b, gemini25)
        prompt_tokens: Number of input tokens
        completion_tokens: Number of output tokens
        
    Returns:
        Cost in USD
    """
    if model not in MODEL_PRICING:
        logger.warning(f"Unknown model '{model}', using $0 cost")
        return 0.0
    
    pricing = MODEL_PRICING[model]
    input_cost = (prompt_tokens / 1_000_000) * pricing["input"]
    output_cost = (completion_tokens / 1_000_000) * pricing["output"]
    
    return input_cost + output_cost

# COMMAND ----------

# MAGIC %md
# MAGIC ## Gateway Monitor Class

# COMMAND ----------

class GatewayMonitor:
    """
    Monitor for tracking AI Gateway usage and metrics during batch jobs.
    
    Tracks:
    - Request counts per model
    - Token usage and costs
    - Performance metrics (latency, errors)
    - Business metrics (match rate)
    """
    
    def __init__(self, job_id: str, job_name: str = None, notebook_path: str = None):
        """
        Initialize monitor for a batch job.
        
        Args:
            job_id: Unique identifier for this job run (e.g., "match_freshfood_2026-01-19")
            job_name: Human-readable job name (e.g., "Makro vs Lotus Fresh Food")
            notebook_path: Path to notebook being executed
        """
        self.job_id = job_id
        self.job_name = job_name or job_id
        self.notebook_path = notebook_path
        self.start_time = datetime.now()
        
        # Initialize metrics
        self.metrics = {
            "total_items": 0,
            "total_requests": 0,
            
            # Token usage
            "total_prompt_tokens": 0,
            "total_completion_tokens": 0,
            "total_tokens": 0,
            
            # Per-model metrics
            "gpt4o_requests": 0,
            "gpt4o_cost": 0.0,
            "llama70b_requests": 0,
            "llama70b_cost": 0.0,
            "gemini25_requests": 0,
            "gemini25_cost": 0.0,
            
            # Performance
            "latencies": [],  # Track all latencies for percentile calculation
            "error_count": 0,
            "retry_count": 0,
            
            # Business metrics
            "matches_found": 0,
            "no_matches": 0,
        }
        
        # Optional: detailed request logs
        self.request_logs = []
        self.enable_request_logging = False  # Set to True for debugging
        
        logger.info(f"✅ Monitor initialized for job: {self.job_id}")
    
    def log_request(
        self, 
        model: str, 
        tokens: Dict[str, int], 
        latency_ms: int,
        cost: float = None,
        status: str = "success",
        error_message: str = None,
        item_id: str = None
    ):
        """
        Log a single LLM request.
        
        Args:
            model: Model name (gpt4o, llama70b, gemini25)
            tokens: Dict with 'prompt_tokens' and 'completion_tokens'
            latency_ms: Response time in milliseconds
            cost: Pre-calculated cost (optional, will calculate if not provided)
            status: "success", "error", or "retry"
            error_message: Error details if status is "error"
            item_id: Product item ID being processed (optional)
        """
        self.metrics["total_requests"] += 1
        
        # Token tracking
        prompt_tokens = tokens.get("prompt_tokens", 0)
        completion_tokens = tokens.get("completion_tokens", 0)
        self.metrics["total_prompt_tokens"] += prompt_tokens
        self.metrics["total_completion_tokens"] += completion_tokens
        self.metrics["total_tokens"] += prompt_tokens + completion_tokens
        
        # Model-specific tracking
        if model in ["gpt4o", "llama70b", "gemini25"]:
            self.metrics[f"{model}_requests"] += 1
            
            # Calculate cost if not provided
            if cost is None:
                cost = calculate_cost(model, prompt_tokens, completion_tokens)
            
            self.metrics[f"{model}_cost"] += cost
        else:
            logger.warning(f"Unknown model: {model}")
        
        # Performance tracking
        self.metrics["latencies"].append(latency_ms)
        
        if status == "error":
            self.metrics["error_count"] += 1
            logger.error(f"Request failed: {error_message}")
        elif status == "retry":
            self.metrics["retry_count"] += 1
        
        # Optional: detailed logging
        if self.enable_request_logging:
            self.request_logs.append({
                "request_id": f"{self.job_id}_{self.metrics['total_requests']}",
                "job_id": self.job_id,
                "timestamp": datetime.now(),
                "model_name": model,
                "item_id": item_id,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
                "latency_ms": latency_ms,
                "status": status,
                "error_message": error_message
            })
    
    def log_match(self, has_match: bool):
        """
        Log match result for a processed item.
        
        Args:
            has_match: Whether a match was found for this item
        """
        self.metrics["total_items"] += 1
        
        if has_match:
            self.metrics["matches_found"] += 1
        else:
            self.metrics["no_matches"] += 1
    
    def get_summary(self) -> Dict[str, Any]:
        """
        Get current metrics summary.
        
        Returns:
            Dict with all current metrics
        """
        duration_sec = (datetime.now() - self.start_time).total_seconds()
        latencies = self.metrics["latencies"]
        
        summary = {
            "job_id": self.job_id,
            "job_name": self.job_name,
            "start_time": self.start_time,
            "duration_minutes": round(duration_sec / 60, 2),
            
            # Volume
            "total_items": self.metrics["total_items"],
            "total_requests": self.metrics["total_requests"],
            
            # Tokens
            "total_prompt_tokens": self.metrics["total_prompt_tokens"],
            "total_completion_tokens": self.metrics["total_completion_tokens"],
            "total_tokens": self.metrics["total_tokens"],
            
            # Costs
            "gpt4o_requests": self.metrics["gpt4o_requests"],
            "gpt4o_cost": round(self.metrics["gpt4o_cost"], 4),
            "llama70b_requests": self.metrics["llama70b_requests"],
            "llama70b_cost": round(self.metrics["llama70b_cost"], 4),
            "gemini25_requests": self.metrics["gemini25_requests"],
            "gemini25_cost": round(self.metrics["gemini25_cost"], 4),
            "total_cost": round(
                self.metrics["gpt4o_cost"] + 
                self.metrics["llama70b_cost"] + 
                self.metrics["gemini25_cost"], 
                4
            ),
            
            # Performance
            "avg_latency_ms": round(sum(latencies) / len(latencies)) if latencies else 0,
            "p95_latency_ms": round(sorted(latencies)[int(len(latencies) * 0.95)]) if len(latencies) > 0 else 0,
            "error_count": self.metrics["error_count"],
            "retry_count": self.metrics["retry_count"],
            "error_rate": round(self.metrics["error_count"] / max(self.metrics["total_requests"], 1), 4),
            
            # Business metrics
            "matches_found": self.metrics["matches_found"],
            "no_matches": self.metrics["no_matches"],
            "match_rate": round(
                self.metrics["matches_found"] / max(self.metrics["total_items"], 1), 
                4
            ),
        }
        
        return summary
    
    def print_summary(self):
        """Print a formatted summary of metrics."""
        summary = self.get_summary()
        
        print("\n" + "="*80)
        print(f"📊 AI GATEWAY MONITORING SUMMARY")
        print("="*80)
        print(f"Job ID:        {summary['job_id']}")
        print(f"Job Name:      {summary['job_name']}")
        print(f"Duration:      {summary['duration_minutes']} minutes")
        print()
        
        print(f"📦 VOLUME")
        print(f"  Items processed:    {summary['total_items']:,}")
        print(f"  API requests made:  {summary['total_requests']:,}")
        print(f"  Requests per item:  {summary['total_requests'] / max(summary['total_items'], 1):.1f}")
        print()
        
        print(f"💰 COST")
        print(f"  GPT-4o:       ${summary['gpt4o_cost']:.4f}  ({summary['gpt4o_requests']} requests)")
        print(f"  Llama-70B:    ${summary['llama70b_cost']:.4f}  ({summary['llama70b_requests']} requests)")
        print(f"  Gemini-2.5:   ${summary['gemini25_cost']:.4f}  ({summary['gemini25_requests']} requests)")
        print(f"  TOTAL:        ${summary['total_cost']:.4f}")
        print(f"  Cost/item:    ${summary['total_cost'] / max(summary['total_items'], 1):.4f}")
        print()
        
        print(f"⚡ PERFORMANCE")
        print(f"  Avg latency:  {summary['avg_latency_ms']} ms")
        print(f"  P95 latency:  {summary['p95_latency_ms']} ms")
        print(f"  Errors:       {summary['error_count']} ({summary['error_rate']*100:.2f}%)")
        print(f"  Retries:      {summary['retry_count']}")
        print()
        
        print(f"🎯 MATCH QUALITY")
        print(f"  Matches found:  {summary['matches_found']}")
        print(f"  No matches:     {summary['no_matches']}")
        print(f"  Match rate:     {summary['match_rate']*100:.2f}%")
        print("="*80 + "\n")
    
    def save_metrics(self):
        """
        Save job metrics to Delta table.
        
        Writes to: ai_gateway.product_matching.job_metrics
        """
        try:
            summary = self.get_summary()
            summary["end_time"] = datetime.now()
            summary["user"] = dbutils.notebook.entry_point.getDbutils().notebook().getContext().userName().get()
            summary["notebook_path"] = self.notebook_path or dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
            
            # Create Spark DataFrame
            spark = SparkSession.builder.getOrCreate()
            metrics_df = spark.createDataFrame([summary])
            
            # Write to Delta table
            metrics_df.write \
                .mode("append") \
                .saveAsTable("ai_gateway.product_matching.job_metrics")
            
            logger.info(f"✅ Metrics saved to ai_gateway.product_matching.job_metrics")
            logger.info(f"   Job ID: {self.job_id}")
            logger.info(f"   Total cost: ${summary['total_cost']:.4f}")
            
            # Also save request logs if enabled
            if self.enable_request_logging and self.request_logs:
                logs_df = spark.createDataFrame(self.request_logs)
                logs_df.write \
                    .mode("append") \
                    .saveAsTable("ai_gateway.product_matching.request_logs")
                logger.info(f"   Request logs saved: {len(self.request_logs)} records")
            
        except Exception as e:
            logger.error(f"❌ Failed to save metrics: {str(e)}")
            raise

# COMMAND ----------

# MAGIC %md
# MAGIC ## Helper Functions

# COMMAND ----------

def estimate_job_cost(num_items: int, models: List[str] = ["gpt4o", "llama70b", "gemini25"]) -> Dict[str, float]:
    """
    Estimate cost for a batch job before running.
    
    Args:
        num_items: Number of items to process
        models: List of models to use (default: all 3)
        
    Returns:
        Dict with cost estimates per model and total
    """
    # Assumptions based on product matching prompts:
    # - ~150 tokens per prompt (instruction + query item + 10 candidates)
    # - ~30 tokens per completion (match indices + brief reasoning)
    
    avg_prompt_tokens = 150
    avg_completion_tokens = 30
    
    estimates = {}
    total = 0.0
    
    for model in models:
        if model in MODEL_PRICING:
            cost_per_item = calculate_cost(model, avg_prompt_tokens, avg_completion_tokens)
            total_cost = cost_per_item * num_items
            estimates[model] = round(total_cost, 4)
            total += total_cost
    
    estimates["total"] = round(total, 4)
    estimates["cost_per_item"] = round(total / num_items, 6)
    
    return estimates


def get_recent_jobs(days: int = 7, limit: int = 10) -> None:
    """
    Display recent job metrics from monitoring table.
    
    Args:
        days: Number of days to look back
        limit: Maximum number of jobs to display
    """
    spark = SparkSession.builder.getOrCreate()
    
    query = f"""
    SELECT 
        job_id,
        job_name,
        start_time,
        duration_minutes,
        total_items,
        total_cost,
        ROUND(total_cost / total_items, 4) as cost_per_item,
        match_rate,
        error_rate
    FROM ai_gateway.product_matching.job_metrics
    WHERE start_time >= CURRENT_DATE - INTERVAL {days} DAYS
    ORDER BY start_time DESC
    LIMIT {limit}
    """
    
    df = spark.sql(query)
    display(df)


# COMMAND ----------

# MAGIC %md
# MAGIC ## Usage Examples

# COMMAND ----------

# Example 1: Simple monitoring
def example_simple_monitoring():
    # Initialize monitor
    monitor = GatewayMonitor(
        job_id="test_job_001",
        job_name="Test Product Matching Run"
    )
    
    # Simulate processing items
    for i in range(10):
        # Log GPT-4o request
        monitor.log_request(
            model="gpt4o",
            tokens={"prompt_tokens": 150, "completion_tokens": 30},
            latency_ms=1200
        )
        
        # Log Llama request
        monitor.log_request(
            model="llama70b",
            tokens={"prompt_tokens": 150, "completion_tokens": 30},
            latency_ms=800
        )
        
        # Log Gemini request
        monitor.log_request(
            model="gemini25",
            tokens={"prompt_tokens": 150, "completion_tokens": 30},
            latency_ms=600
        )
        
        # Log match result (70% match rate)
        monitor.log_match(has_match=(i % 10 < 7))
    
    # Print summary
    monitor.print_summary()
    
    # Save to table (commented out for example)
    # monitor.save_metrics()

# Uncomment to run example:
# example_simple_monitoring()

# COMMAND ----------

# Example 2: Cost estimation
print("💰 Cost Estimation for Batch Job")
print("-" * 50)

estimates = estimate_job_cost(num_items=10000)
print(f"Processing 10,000 items with 3 models:")
print(f"  GPT-4o:     ${estimates['gpt4o']:.2f}")
print(f"  Llama-70B:  ${estimates['llama70b']:.2f}")
print(f"  Gemini-2.5: ${estimates['gemini25']:.2f}")
print(f"  TOTAL:      ${estimates['total']:.2f}")
print(f"  Per item:   ${estimates['cost_per_item']:.6f}")

# COMMAND ----------

print("✅ Monitoring notebook loaded successfully!")
print(f"   Model pricing configured for: {', '.join(MODEL_PRICING.keys())}")
print(f"   Tables: ai_gateway.product_matching.job_metrics")
