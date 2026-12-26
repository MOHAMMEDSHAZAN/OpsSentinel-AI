"""Tenant-scoped Redis caching layer with stampede protection and hit/miss telemetry."""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Callable
from typing import Any


class EnterpriseCache:
    """Organization-scoped cache backed by Redis with safe in-memory fallback for local dev."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._key_locks: dict[str, threading.Lock] = {}
        self._local: dict[str, tuple[float, str]] = {}
        self._redis = None
        self._redis_checked = False
        self.hits = 0
        self.misses = 0

    def _get_redis(self):
        if self._redis_checked:
            return self._redis
        self._redis_checked = True
        redis_url = os.getenv("REDIS_URL", "").strip()
        if not redis_url:
            return None
        try:
            import redis  # type: ignore[import-untyped]

            client = redis.Redis.from_url(redis_url, socket_connect_timeout=0.4, socket_timeout=0.4)
            client.ping()
            self._redis = client
        except Exception:
            self._redis = None
        return self._redis

    def _full_key(self, organization_id: str, namespace: str, key: str) -> str:
        return f"opssentinel:cache:{organization_id}:{namespace}:{key}"

    def _get_key_lock(self, full_key: str) -> threading.Lock:
        with self._lock:
            if full_key not in self._key_locks:
                self._key_locks[full_key] = threading.Lock()
            return self._key_locks[full_key]

    def get_or_set(
        self,
        organization_id: str,
        namespace: str,
        key: str,
        loader: Callable[[], Any],
        *,
        ttl_seconds: int = 30,
    ) -> Any:
        """Read from tenant-scoped cache or compute once under a per-key stampede lock."""
        full_key = self._full_key(organization_id, namespace, key)
        raw = self._read_raw(full_key)
        if raw is not None:
            self.hits += 1
            return json.loads(raw)

        key_lock = self._get_key_lock(full_key)
        with key_lock:
            raw_again = self._read_raw(full_key)
            if raw_again is not None:
                self.hits += 1
                return json.loads(raw_again)
            self.misses += 1
            value = loader()
            self._write_raw(full_key, json.dumps(value, default=str), ttl_seconds)
            return value

    def _read_raw(self, full_key: str) -> str | None:
        r = self._get_redis()
        if r is not None:
            try:
                val = r.get(full_key)
                return val.decode("utf-8") if isinstance(val, bytes) else val
            except Exception:
                pass
        with self._lock:
            item = self._local.get(full_key)
            if item is None:
                return None
            exp, data = item
            if time.monotonic() > exp:
                del self._local[full_key]
                return None
            return data

    def _write_raw(self, full_key: str, payload: str, ttl_seconds: int) -> None:
        r = self._get_redis()
        if r is not None:
            try:
                r.setex(full_key, ttl_seconds, payload)
                return
            except Exception:
                pass
        with self._lock:
            self._local[full_key] = (time.monotonic() + ttl_seconds, payload)

    def invalidate_org(self, organization_id: str, namespace: str | None = None) -> None:
        """Invalidate all cached entries for an organization (or a specific namespace)."""
        prefix = (
            f"opssentinel:cache:{organization_id}:{namespace}:"
            if namespace
            else f"opssentinel:cache:{organization_id}:"
        )
        r = self._get_redis()
        if r is not None:
            try:
                for k in r.scan_iter(match=f"{prefix}*", count=100):
                    r.delete(k)
            except Exception:
                pass
        with self._lock:
            to_del = [k for k in self._local if k.startswith(prefix)]
            for k in to_del:
                del self._local[k]

    def stats(self) -> dict:
        total = self.hits + self.misses
        return {
            "backend": "redis" if self._get_redis() is not None else "in_memory_fallback",
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate_pct": round((self.hits / total) * 100, 2) if total else 0.0,
        }


enterprise_cache = EnterpriseCache()
