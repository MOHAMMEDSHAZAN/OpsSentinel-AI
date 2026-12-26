"""Public demonstration mode guards: sliding-window rate limiting and network/action isolation."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, status

from app.core.config import get_settings


class SlidingWindowRateLimiter:
    """In-memory per-IP sliding window rate limiter for public demo mode."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, max_requests: int, window_seconds: int = 60) -> bool:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= max_requests:
                return False
            q.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


demo_rate_limiter = SlidingWindowRateLimiter()


def ensure_demo_allows_external_target(is_demo_target: bool) -> None:
    """Block arbitrary external network targets when PUBLIC_DEMO_MODE is active."""
    if get_settings().is_public_demo and not is_demo_target:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="External network targets are disabled in public demo mode.",
        )
