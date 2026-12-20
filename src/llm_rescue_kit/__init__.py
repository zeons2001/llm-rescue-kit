"""llm-rescue-kit: fixes for the everyday problems of building with LLM APIs."""

from .cache import LLMCache, make_key
from .guard import GuardResult, scan_prompt_injection, wrap_untrusted
from .json_repair import (JSONRepairError, SchemaError, parse_llm_json,
                          repair_json, validate_schema)
from .retry import get_retry_after, is_retryable, retry_llm
from .tokens import CostEstimate, estimate_cost, estimate_tokens, fits_context

__version__ = "0.1.0"

__all__ = [
    "LLMCache", "make_key",
    "GuardResult", "scan_prompt_injection", "wrap_untrusted",
    "JSONRepairError", "SchemaError", "parse_llm_json", "repair_json", "validate_schema",
    "get_retry_after", "is_retryable", "retry_llm",
    "CostEstimate", "estimate_cost", "estimate_tokens", "fits_context",
    "__version__",
]
