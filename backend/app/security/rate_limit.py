from __future__ import annotations

import time
from typing import Dict, Tuple


class RateLimitExceeded(Exception):
    def __init__(self, key: str, retry_after_seconds: float) -> None:
        super().__init__(f"Rate limit exceeded for '{key}'. Retry after {retry_after_seconds:.2f}s")
        self.key = key
        self.retry_after_seconds = retry_after_seconds


class TokenBucketRateLimiter:
    """In-memory async-safe Token Bucket rate limiter (with Redis-compatible interface)."""

    def __init__(self) -> None:
        # key -> (tokens, last_refill_timestamp)
        self._buckets: Dict[str, Tuple[float, float]] = {}

    def check_and_consume(
        self,
        key: str,
        capacity: int,
        refill_rate_per_second: float,
        tokens: int = 1,
    ) -> bool:
        now = time.monotonic()
        current_tokens, last_refill = self._buckets.get(key, (float(capacity), now))

        elapsed = max(0.0, now - last_refill)
        refilled = min(float(capacity), current_tokens + elapsed * refill_rate_per_second)

        if refilled >= tokens:
            self._buckets[key] = (refilled - tokens, now)
            return True

        self._buckets[key] = (refilled, now)
        return False

    def enforce(
        self,
        key: str,
        capacity: int,
        refill_rate_per_second: float,
        tokens: int = 1,
    ) -> None:
        if not self.check_and_consume(key, capacity, refill_rate_per_second, tokens):
            current_tokens, _ = self._buckets[key]
            deficit = tokens - current_tokens
            retry_after = deficit / max(0.001, refill_rate_per_second)
            raise RateLimitExceeded(key=key, retry_after_seconds=retry_after)
