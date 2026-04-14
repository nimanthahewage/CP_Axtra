# Databricks notebook source
# MAGIC %md
# MAGIC # AI Gateway Guardrails for Product Matching
# MAGIC 
# MAGIC This notebook contains guardrails to be applied before sending requests to LLM APIs.
# MAGIC 
# MAGIC **Usage:**
# MAGIC ```python
# MAGIC %run /Workspace/ai-gateway-product-matching/guardrails
# MAGIC 
# MAGIC # Apply guardrails
# MAGIC safe_prompt = apply_guardrails(prompt)
# MAGIC ```

# COMMAND ----------

# MAGIC %md
# MAGIC ## Import Required Libraries

# COMMAND ----------

import re
from typing import Tuple, Dict, Any
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Guardrail Functions

# COMMAND ----------

def validate_input_length(prompt: str, max_length: int = 2000) -> bool:
    """
    Validate that prompt length is within acceptable range.
    
    Product matching prompts typically include:
    - Query item description (~50-200 chars)
    - 10 candidate items (~500-1000 chars)
    - Instruction template (~500 chars)
    
    Total: ~1000-1500 chars typical, 2000 max safe
    
    Args:
        prompt: Input prompt to validate
        max_length: Maximum allowed length (default: 2000)
        
    Returns:
        True if valid
        
    Raises:
        ValueError: If prompt exceeds max_length
    """
    prompt_length = len(prompt)
    
    if prompt_length > max_length:
        logger.error(f"Input validation failed: {prompt_length} chars (max: {max_length})")
        raise ValueError(
            f"Input too long: {prompt_length} characters (max: {max_length}). "
            f"Consider reducing number of candidates or simplifying descriptions."
        )
    
    if prompt_length < 10:
        logger.error(f"Input validation failed: {prompt_length} chars (too short)")
        raise ValueError("Input too short: must be at least 10 characters")
    
    logger.debug(f"Length validation passed: {prompt_length} chars")
    return True


def validate_input_format(prompt: str) -> bool:
    """
    Validate that prompt has expected structure for product matching.
    
    Expected format:
    - Should contain some text (not just whitespace)
    - Should not be empty
    - Should not contain only special characters
    
    Args:
        prompt: Input prompt to validate
        
    Returns:
        True if valid
        
    Raises:
        ValueError: If format is invalid
    """
    # Check for empty/whitespace-only
    if not prompt or not prompt.strip():
        logger.error("Format validation failed: empty or whitespace-only input")
        raise ValueError("Empty prompt: input cannot be empty or whitespace-only")
    
    # Check for minimum content (at least some alphanumeric or Thai characters)
    # Thai unicode range: \u0E00-\u0E7F
    has_content = bool(re.search(r'[\w\u0E00-\u0E7F]', prompt))
    
    if not has_content:
        logger.error("Format validation failed: no meaningful content detected")
        raise ValueError("Invalid format: prompt must contain alphanumeric or Thai text")
    
    logger.debug("Format validation passed")
    return True


def detect_pii_thai(text: str) -> Tuple[str, bool]:
    """
    Detect and optionally mask Thai PII in text.
    
    Currently LOW PRIORITY for product matching (product names are clean),
    but included for future use if customer data ever gets mixed in.
    
    Patterns detected:
    - Thai phone numbers: 08x-xxx-xxxx, 06x-xxx-xxxx, 09x-xxx-xxxx
    - Thai national ID: 13-digit numbers
    - Email addresses
    
    Args:
        text: Input text to scan for PII
        
    Returns:
        Tuple of (masked_text, pii_found)
        - masked_text: Text with PII replaced by placeholders
        - pii_found: Boolean indicating if any PII was detected
    """
    pii_found = False
    masked_text = text
    
    # Thai phone numbers (mobile): 08x, 06x, 09x followed by 8 digits
    phone_pattern = r'\b0[689]\d{8}\b'
    if re.search(phone_pattern, masked_text):
        masked_text = re.sub(phone_pattern, '[PHONE_REDACTED]', masked_text)
        pii_found = True
        logger.warning("PII detected: Thai phone number(s) masked")
    
    # Thai national ID: 13 consecutive digits
    thai_id_pattern = r'\b\d{13}\b'
    if re.search(thai_id_pattern, masked_text):
        masked_text = re.sub(thai_id_pattern, '[ID_REDACTED]', masked_text)
        pii_found = True
        logger.warning("PII detected: Thai national ID(s) masked")
    
    # Email addresses
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    if re.search(email_pattern, masked_text):
        masked_text = re.sub(email_pattern, '[EMAIL_REDACTED]', masked_text)
        pii_found = True
        logger.warning("PII detected: Email address(es) masked")
    
    return masked_text, pii_found


def validate_output_format(response: Any, expected_format: str = "list") -> bool:
    """
    Validate that LLM response has expected format.
    
    For product matching, we expect:
    - List format: [1, 2, 5] or [] (list of candidate indices)
    - Dict format: {"match_index": 2, "reasoning": "..."}
    
    Args:
        response: LLM response to validate
        expected_format: "list" or "dict"
        
    Returns:
        True if valid
        
    Raises:
        ValueError: If response format is invalid
    """
    if expected_format == "list":
        if not isinstance(response, list):
            logger.error(f"Output validation failed: expected list, got {type(response)}")
            raise ValueError(f"Invalid output format: expected list, got {type(response).__name__}")
        
        # Check all elements are integers
        if not all(isinstance(x, int) for x in response):
            logger.error("Output validation failed: list contains non-integer values")
            raise ValueError("Invalid output format: list must contain only integers")
        
        logger.debug(f"Output validation passed: list with {len(response)} items")
        return True
    
    elif expected_format == "dict":
        if not isinstance(response, dict):
            logger.error(f"Output validation failed: expected dict, got {type(response)}")
            raise ValueError(f"Invalid output format: expected dict, got {type(response).__name__}")
        
        # Check required keys
        if "match_index" not in response:
            logger.error("Output validation failed: missing 'match_index' key")
            raise ValueError("Invalid output format: dict must contain 'match_index' key")
        
        logger.debug("Output validation passed: dict format")
        return True
    
    else:
        raise ValueError(f"Unknown expected_format: {expected_format}")


def apply_guardrails(prompt: str, enable_pii_detection: bool = False) -> str:
    """
    Apply all guardrails to input prompt before sending to LLM.
    
    Guardrails applied:
    1. Length validation (max 2000 chars)
    2. Format validation (not empty, contains text)
    3. Optional: PII detection and masking
    
    Args:
        prompt: Input prompt to validate and sanitize
        enable_pii_detection: Whether to detect and mask PII (default: False)
        
    Returns:
        Sanitized prompt (possibly with PII masked)
        
    Raises:
        ValueError: If any guardrail check fails
    """
    logger.info("Applying guardrails to input...")
    
    # 1. Validate length
    validate_input_length(prompt)
    
    # 2. Validate format
    validate_input_format(prompt)
    
    # 3. Optional: PII detection
    if enable_pii_detection:
        prompt, pii_found = detect_pii_thai(prompt)
        if pii_found:
            logger.warning("PII was detected and masked in input")
    
    logger.info(" All guardrails passed")
    return prompt


# COMMAND ----------

# MAGIC %md
# MAGIC ## Usage Examples

# COMMAND ----------

# Example 1: Valid product matching prompt
try:
    test_prompt = """
    Query: CP บาโลน่าหมู 200 ก.
    
    Candidates:
    1. ซีพี บาโลนาหมู 200g
    2. มิลแลค โกลด์ ครีม 1 ล.
    3. CP Bologna Pork 200g
    """
    
    safe_prompt = apply_guardrails(test_prompt)
    print(" Example 1 passed")
except ValueError as e:
    print(f" Example 1 failed: {e}")

# COMMAND ----------

# Example 2: Prompt too long (should fail)
try:
    long_prompt = "x" * 3000
    safe_prompt = apply_guardrails(long_prompt)
    print(" Example 2 should have failed but didn't")
except ValueError as e:
    print(f" Example 2 correctly caught error: {e}")

# COMMAND ----------

# Example 3: PII detection (optional)
try:
    prompt_with_pii = "ติดต่อ: 0812345678 หรือ 1234567890123"
    safe_prompt = apply_guardrails(prompt_with_pii, enable_pii_detection=True)
    print(f" Example 3 passed")
    print(f"   Original: {prompt_with_pii}")
    print(f"   Masked:   {safe_prompt}")
except ValueError as e:
    print(f" Example 3 failed: {e}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Guardrail Configuration (Adjustable)

# COMMAND ----------

# Configuration that can be adjusted per use case
GUARDRAIL_CONFIG = {
    "max_prompt_length": 2000,  # Max characters in prompt
    "min_prompt_length": 10,    # Min characters in prompt
    "enable_pii_detection": False,  # Set to True if product data might contain customer PII
    "block_on_pii": False,      # If True, raise error when PII found; if False, just mask it
    "log_level": "INFO"         # DEBUG, INFO, WARNING, ERROR
}

def get_config(key: str) -> Any:
    """Get guardrail configuration value"""
    return GUARDRAIL_CONFIG.get(key)

def set_config(key: str, value: Any) -> None:
    """Update guardrail configuration"""
    GUARDRAIL_CONFIG[key] = value
    logger.info(f"Config updated: {key} = {value}")

# COMMAND ----------

print(" Guardrails notebook loaded successfully!")
print(f"   Max prompt length: {GUARDRAIL_CONFIG['max_prompt_length']} chars")
print(f"   PII detection: {'Enabled' if GUARDRAIL_CONFIG['enable_pii_detection'] else 'Disabled'}")
