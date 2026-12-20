"""Estimate tokens and cost *before* you send a request.

If ``tiktoken`` is installed it is used for accurate counts on OpenAI-style
tokenizers. Otherwise a fast heuristic is used (about 4 characters per token
for Latin text, about 1 token per character for CJK text). Other providers
use different tokenizers, so treat results as estimates.

Prices change often, so this module ships **no built-in price list**: pass
the current price per million tokens from your provider's pricing page.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

__all__ = ["estimate_tokens", "estimate_cost", "fits_context", "CostEstimate"]


def _is_cjk(ch: str) -> bool:
    code = ord(ch)
    return (0x3040 <= code <= 0x30FF or 0x3400 <= code <= 0x4DBF or
            0x4E00 <= code <= 0x9FFF or 0xAC00 <= code <= 0xD7AF or
            0xF900 <= code <= 0xFAFF)


def _heuristic(text: str) -> int:
    cjk = sum(1 for ch in text if _is_cjk(ch))
    other = len(text) - cjk
    return cjk + math.ceil(other / 4)


def estimate_tokens(text: str, encoding: Optional[str] = "cl100k_base") -> int:
    """Estimate the number of tokens in ``text``.

    Set ``encoding=None`` to always use the heuristic.
    """
    if not text:
        return 0
    if encoding:
        try:
            import tiktoken  # type: ignore

            return len(tiktoken.get_encoding(encoding).encode(text))
        except Exception:  # noqa: BLE001 - not installed / unknown encoding
            pass
    return _heuristic(text)


@dataclass(frozen=True)
class CostEstimate:
    input_tokens: int
    output_tokens: int
    input_cost: float
    output_cost: float

    @property
    def total_cost(self) -> float:
        return self.input_cost + self.output_cost

    def __str__(self) -> str:
        return (f"{self.input_tokens} input + {self.output_tokens} output tokens "
                f"= ${self.total_cost:.6f}")


def estimate_cost(
    prompt: str,
    *,
    input_price_per_million: float,
    output_price_per_million: float = 0.0,
    expected_output_tokens: int = 0,
    encoding: Optional[str] = "cl100k_base",
) -> CostEstimate:
    """Estimate what a request will cost.

    Example::

        est = estimate_cost(prompt, input_price_per_million=3.0,
                            output_price_per_million=15.0,
                            expected_output_tokens=500)
        print(est.total_cost)
    """
    if input_price_per_million < 0 or output_price_per_million < 0:
        raise ValueError("prices must be >= 0")
    tokens_in = estimate_tokens(prompt, encoding)
    return CostEstimate(
        input_tokens=tokens_in,
        output_tokens=expected_output_tokens,
        input_cost=tokens_in * input_price_per_million / 1_000_000,
        output_cost=expected_output_tokens * output_price_per_million / 1_000_000,
    )


def fits_context(prompt: str, context_window: int, reserved_output_tokens: int = 1024,
                 encoding: Optional[str] = "cl100k_base") -> bool:
    """Return True if the prompt plus reserved output fits in the context window."""
    return estimate_tokens(prompt, encoding) + reserved_output_tokens <= context_window
