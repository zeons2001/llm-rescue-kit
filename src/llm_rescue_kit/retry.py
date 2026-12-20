"""Retry LLM API calls on rate limits, timeouts and overloaded servers.

Works with any SDK (OpenAI, Anthropic, Google, Mistral, plain ``requests`` /
``httpx``...) because it looks at the *shape* of the exception (status code,
class name, ``Retry-After`` header) instead of importing provider packages.
"""

from __future__ import annotations

import asyncio
import functools
import inspect
import logging
import random
import time
from typing import Any, Callable, Iterable, Optional, Tuple, Type

__all__ = ["retry_llm", "is_retryable", "get_retry_after", "RETRYABLE_STATUS"]

logger = logging.getLogger("llm_rescue_kit.retry")

#: HTTP status codes that are usually safe to retry.
RETRYABLE_STATUS = frozenset({408, 409, 425, 429, 500, 502, 503, 504, 529})

_RETRYABLE_NAME_HINTS = (
    "ratelimit", "rate_limit", "timeout", "timedout", "overloaded",
    "apiconnection", "connectionerror", "serviceunavailable",
    "internalserver", "resourceexhausted", "toomanyrequests",
)


def _status_of(exc: BaseException) -> Optional[int]:
    for attr in ("status_code", "status", "http_status", "code"):
        value = getattr(exc, attr, None)
        if isinstance(value, int):
            return value
    response = getattr(exc, "response", None)
    if response is not None:
        for attr in ("status_code", "status"):
            value = getattr(response, attr, None)
            if isinstance(value, int):
                return value
    return None


def is_retryable(exc: BaseException) -> bool:
    """Guess whether an exception from an LLM call is worth retrying."""
    if isinstance(exc, (TimeoutError, ConnectionError, asyncio.TimeoutError)):
        return True
    status = _status_of(exc)
    if status is not None:
        return status in RETRYABLE_STATUS
    name = type(exc).__name__.lower()
    return any(hint in name for hint in _RETRYABLE_NAME_HINTS)


def get_retry_after(exc: BaseException) -> Optional[float]:
    """Read the ``Retry-After`` value (seconds) from an exception, if any."""
    value = getattr(exc, "retry_after", None)
    if value is None:
        response = getattr(exc, "response", None)
        headers = getattr(response, "headers", None) or getattr(exc, "headers", None)
        if headers is not None:
            try:
                value = headers.get("retry-after") or headers.get("Retry-After")
            except AttributeError:
                value = None
    if value is None:
        return None
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        return None
    return max(0.0, seconds)


def _compute_delay(attempt: int, base: float, maximum: float, jitter: bool,
                   retry_after: Optional[float]) -> float:
    if retry_after is not None:
        return min(retry_after, maximum)
    delay = min(maximum, base * (2 ** (attempt - 1)))
    if jitter:
        delay = random.uniform(0, delay)  # "full jitter"
    return delay


def retry_llm(
    _func: Optional[Callable] = None,
    *,
    max_attempts: int = 5,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    jitter: bool = True,
    retry_on: Optional[Iterable[Type[BaseException]]] = None,
    on_retry: Optional[Callable[[int, BaseException, float], Any]] = None,
    sleep: Optional[Callable[[float], Any]] = None,
):
    """Decorator that retries a sync or async LLM call with exponential backoff.

    Usage::

        @retry_llm
        def ask(prompt): ...

        @retry_llm(max_attempts=3, base_delay=2)
        async def ask_async(prompt): ...

    Args:
        max_attempts: total tries including the first one.
        base_delay: first backoff delay in seconds (doubles every attempt).
        max_delay: upper bound for one delay.
        jitter: randomise delays so many clients don't retry in lockstep.
        retry_on: extra exception classes that should always be retried.
        on_retry: callback ``(attempt, exception, delay)`` called before sleeping.
        sleep: custom sleep function (useful in tests).
    """
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")
    extra: Tuple[Type[BaseException], ...] = tuple(retry_on or ())

    def should_retry(exc: BaseException) -> bool:
        return (extra and isinstance(exc, extra)) or is_retryable(exc)

    def decorator(func: Callable) -> Callable:
        if inspect.iscoroutinefunction(func):
            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs):
                for attempt in range(1, max_attempts + 1):
                    try:
                        return await func(*args, **kwargs)
                    except Exception as exc:  # noqa: BLE001
                        if attempt >= max_attempts or not should_retry(exc):
                            raise
                        delay = _compute_delay(attempt, base_delay, max_delay,
                                               jitter, get_retry_after(exc))
                        logger.warning("LLM call failed (%s), retry %d/%d in %.2fs",
                                       type(exc).__name__, attempt, max_attempts - 1, delay)
                        if on_retry:
                            on_retry(attempt, exc, delay)
                        if sleep:
                            result = sleep(delay)
                            if inspect.isawaitable(result):
                                await result
                        else:
                            await asyncio.sleep(delay)
            return async_wrapper

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as exc:  # noqa: BLE001
                    if attempt >= max_attempts or not should_retry(exc):
                        raise
                    delay = _compute_delay(attempt, base_delay, max_delay,
                                           jitter, get_retry_after(exc))
                    logger.warning("LLM call failed (%s), retry %d/%d in %.2fs",
                                   type(exc).__name__, attempt, max_attempts - 1, delay)
                    if on_retry:
                        on_retry(attempt, exc, delay)
                    (sleep or time.sleep)(delay)
        return wrapper

    if _func is not None and callable(_func):
        return decorator(_func)
    return decorator
