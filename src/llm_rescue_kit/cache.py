"""Cache LLM responses so identical requests don't cost twice.

Great for development, tests, notebooks and evaluation runs where the same
prompt is sent again and again.
"""

from __future__ import annotations

import functools
import hashlib
import json
import os
import threading
import time
from typing import Any, Callable, Dict, Optional

__all__ = ["LLMCache", "make_key"]

_MISSING = object()


def make_key(*args: Any, **kwargs: Any) -> str:
    """Build a stable cache key from request parameters (model, messages, ...)."""
    payload = json.dumps({"args": args, "kwargs": kwargs}, sort_keys=True,
                         default=str, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class LLMCache:
    """A small in-memory cache with optional JSON-file persistence and TTL.

    Example::

        cache = LLMCache(path=".llm_cache.json", ttl_seconds=86400)

        @cache.cached
        def ask(model, prompt):
            return client.chat(model=model, prompt=prompt)

    Only cache JSON-serialisable results (e.g. the text of a reply) if you
    use ``path``.
    """

    def __init__(self, path: Optional[str] = None, ttl_seconds: Optional[float] = None,
                 max_entries: int = 10_000):
        self.path = path
        self.ttl = ttl_seconds
        self.max_entries = max_entries
        self.hits = 0
        self.misses = 0
        self._lock = threading.Lock()
        self._data: Dict[str, Dict[str, Any]] = {}
        if path and os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    self._data = json.load(fh)
            except (OSError, json.JSONDecodeError):
                self._data = {}

    # -- basic operations -------------------------------------------------
    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                return default
            if self.ttl is not None and time.time() - entry["t"] > self.ttl:
                del self._data[key]
                return default
            return entry["v"]

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            self._data[key] = {"v": value, "t": time.time()}
            if len(self._data) > self.max_entries:
                oldest = min(self._data, key=lambda k: self._data[k]["t"])
                del self._data[oldest]
            self._save()

    def clear(self) -> None:
        with self._lock:
            self._data.clear()
            self._save()

    def __len__(self) -> int:
        return len(self._data)

    def _save(self) -> None:
        if not self.path:
            return
        tmp = f"{self.path}.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self._data, fh, ensure_ascii=False)
        os.replace(tmp, self.path)

    # -- helpers ----------------------------------------------------------
    def get_or_call(self, key: str, fn: Callable[[], Any]) -> Any:
        value = self.get(key, _MISSING)
        if value is not _MISSING:
            self.hits += 1
            return value
        self.misses += 1
        value = fn()
        self.set(key, value)
        return value

    def cached(self, func: Callable) -> Callable:
        """Decorator: cache results by the function name and its arguments."""
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            key = make_key(func.__qualname__, *args, **kwargs)
            return self.get_or_call(key, lambda: func(*args, **kwargs))
        return wrapper
