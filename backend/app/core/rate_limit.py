"""
Thread-safe in-memory sliding-window rate limiter for CareerLens AI.

Operational note:
- Keys by `(scope, client_ip)` using `request.client.host` directly so spoofed
  `X-Forwarded-For` headers cannot bypass limits. Deployments behind a trusted
  reverse proxy must configure Starlette/Uvicorn ProxyHeadersMiddleware with
  explicit trusted hosts rather than trusting raw forwarded headers here.
- Suitable for single-worker local/staging processes; multi-worker production
  deployments should use a shared store (e.g. Redis) behind the same dependency
  interface.
"""

from __future__ import annotations

from collections import OrderedDict, deque
import math
import threading
import time
from typing import Callable

from fastapi import Depends, HTTPException, Request, status

from app.core.config import Settings, get_settings

_MAX_TRACKED_KEYS = 10_000


class InMemoryRateLimiter:
    """Bounded, thread-safe sliding-window rate limiter."""

    def __init__(self, max_keys: int = _MAX_TRACKED_KEYS) -> None:
        self.max_keys = max(100, max_keys)
        self._lock = threading.Lock()
        self._buckets: OrderedDict[tuple[str, str], deque[float]] = OrderedDict()

    def check_and_record(
        self,
        *,
        scope: str,
        client_id: str,
        limit: int,
        window_seconds: int,
    ) -> tuple[bool, int]:
        """
        Verify quota for `(scope, client_id)` and record the request timestamp if allowed.
        Returns `(allowed, retry_after_seconds)`.
        """
        now = time.monotonic()
        cutoff = now - window_seconds
        key = (scope, client_id)

        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = deque()
                self._buckets[key] = bucket
            else:
                self._buckets.move_to_end(key)

            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= limit:
                oldest = bucket[0]
                retry_after = max(1, int(math.ceil((oldest + window_seconds) - now)))
                return False, retry_after

            bucket.append(now)

            # Evict expired or oldest entries if bucket table exceeds max_keys
            while len(self._buckets) > self.max_keys:
                old_key, old_bucket = self._buckets.popitem(last=False)
                # Preserve actively tracked non-expired key? Popping oldest keeps O(1) bounded memory.
                _ = old_key, old_bucket

        return True, 0

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


_rate_limiter = InMemoryRateLimiter()


def reset_rate_limiter() -> None:
    """Clear all in-memory rate-limit counters (used in deterministic tests)."""
    _rate_limiter.reset()


def _resolve_client_identifier(request: Request) -> str:
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def rate_limit(scope: str, limit_attr: str) -> Callable[..., None]:
    """Return a FastAPI route dependency enforcing a sliding-window per-IP quota."""

    def _dependency(
        request: Request,
        settings: Settings = Depends(get_settings),
    ) -> None:
        if not settings.RATE_LIMIT_ENABLED:
            return
        limit = int(getattr(settings, limit_attr))
        window_seconds = int(settings.RATE_LIMIT_WINDOW_SECONDS)
        client_id = _resolve_client_identifier(request)

        allowed, retry_after = _rate_limiter.check_and_record(
            scope=scope,
            client_id=client_id,
            limit=limit,
            window_seconds=window_seconds,
        )
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please try again later.",
                headers={"Retry-After": str(retry_after)},
            )

    return _dependency
