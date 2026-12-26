"""Public demonstration mode guards: sliding-window rate limiting and network/action isolation."""

from __future__ import annotations

import os
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, status

from app.core.config import get_settings


class SlidingWindowRateLimiter:
    """Per-IP sliding window rate limiter with optional Redis shared state for multi-worker deployments."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        self._redis_client = None
        self._redis_checked = False

    def _get_redis(self):
        if self._redis_checked:
            return self._redis_client
        self._redis_checked = True
        redis_url = os.getenv("REDIS_URL", "").strip()
        if not redis_url:
            return None
        try:
            import redis  # type: ignore[import-untyped]

            client = redis.Redis.from_url(redis_url, socket_connect_timeout=0.5, socket_timeout=0.5)
            client.ping()
            self._redis_client = client
        except Exception:
            self._redis_client = None
        return self._redis_client

    def allow(self, key: str, max_requests: int, window_seconds: int = 60) -> bool:
        redis_client = self._get_redis()
        if redis_client is not None:
            try:
                now_ms = int(time.time() * 1000)
                cutoff_ms = now_ms - (window_seconds * 1000)
                rkey = f"opssentinel:demo_rl:{key}"
                pipe = redis_client.pipeline()
                pipe.zremrangebyscore(rkey, 0, cutoff_ms)
                pipe.zcard(rkey)
                pipe.zadd(rkey, {f"{now_ms}-{time.monotonic_ns()}": now_ms})
                pipe.expire(rkey, window_seconds + 5)
                _, current_count, _, _ = pipe.execute()
                return int(current_count) < max_requests
            except Exception:
                if os.getenv("REQUIRE_SHARED_DEMO_STATE", "false").lower() == "true":
                    return False

        if os.getenv("REQUIRE_SHARED_DEMO_STATE", "false").lower() == "true":
            return False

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


def ensure_demo_blocks_external_integrations(feature_name: str) -> None:
    """Block configuring or querying external integrations in public demo mode."""
    if get_settings().is_public_demo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"{feature_name} cannot be configured or queried in public demo mode.",
        )
