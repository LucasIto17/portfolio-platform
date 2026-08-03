"""In-process token-bucket rate limiter.

Used both to throttle outbound calls to the free Yahoo/FRED endpoints (protect
their quota and our own circuit breaker) and, keyed per-client-IP, to
rate-limit inbound auth endpoints. A single-process token bucket is
sufficient for the vertical slice; a multi-worker production deployment
should back this with Redis (`INCR` + `EXPIRE`) instead — noted here rather
than built, since it would add a Redis round-trip to every request without
being exercised by anything in this repo's test suite yet.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class TokenBucket:
    capacity: int
    refill_per_second: float
    _tokens: float = field(init=False)
    _last_refill: float = field(init=False)

    def __post_init__(self) -> None:
        self._tokens = float(self.capacity)
        self._last_refill = time.monotonic()

    def _refill(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_refill
        self._tokens = min(self.capacity, self._tokens + elapsed * self.refill_per_second)
        self._last_refill = now

    def try_consume(self, tokens: int = 1) -> bool:
        self._refill()
        if self._tokens >= tokens:
            self._tokens -= tokens
            return True
        return False


class KeyedRateLimiter:
    """Per-key (e.g. per client IP or per provider) token buckets."""

    def __init__(self, capacity: int, refill_per_second: float) -> None:
        self._capacity = capacity
        self._refill_per_second = refill_per_second
        self._buckets: dict[str, TokenBucket] = {}

    def allow(self, key: str) -> bool:
        bucket = self._buckets.setdefault(key, TokenBucket(self._capacity, self._refill_per_second))
        return bucket.try_consume()
