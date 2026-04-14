# Databricks notebook source
# Insert test log entry

spark.sql("""
INSERT INTO dev.t4_aa_items_mapping.llama_inference_table_payload
VALUES (
  'cb1cac46-8c75-48c8-99fe-9d1d6b65ea16',
  1768949817023,
  '2026-01-21',
  'databricks-meta-llama-3-3-70b-instruct',
  200,
  2841,
  '{"messages": [{"role": "user", "content": "What is 10+10?"}]}',
  '{"id": "chatcmpl_f0410087-e3ec-4962-8f2f-cb3de60be6aa", "object": "chat.completion", "created": 1768949819, "model": "meta-llama-3.3-70b-instruct-121024", "choices": [{"index": 0, "message": {"role": "assistant", "content": "20"}, "finish_reason": "stop", "logprobs": null}], "usage": {"prompt_tokens": 23, "completion_tokens": 2, "total_tokens": 25}}',
  NULL,
  23,
  2,
  25
)
""")

print("✓ Log entry inserted!")

# COMMAND ----------

# Verify insertion
df = spark.sql("""
SELECT * FROM dev.t4_aa_items_mapping.llama_inference_table_payload
ORDER BY timestamp_ms DESC
LIMIT 5
""")

print(f"Total rows: {df.count()}")
df.display()
