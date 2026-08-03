"""Cache backend abstraction. `InMemoryTTLCache` is used in tests and can run
without Redis; `RedisTTLCache` is the production backend. Both implement the
same tiny protocol so provider adapters don't care which one is wired in.
"""

from __future__ import annotations

import json
import time
from typing import Any, Protocol


class CacheBackend(Protocol):
    def get(self, key: str) -> Any | None: ...
    def set(self, key: str, value: Any, ttl_seconds: int) -> None: ...


class InMemoryTTLCache:
    def __init__(self) -> None:
        self._store: dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if time.monotonic() > expires_at:
            del self._store[key]
            return None
        return value

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        self._store[key] = (time.monotonic() + ttl_seconds, value)


class RedisTTLCache:
    def __init__(self, redis_client: Any) -> None:
        self._redis = redis_client

    def get(self, key: str) -> Any | None:
        raw = self._redis.get(key)
        if raw is None:
            return None
        return json.loads(raw)

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        self._redis.setex(key, ttl_seconds, json.dumps(value))
