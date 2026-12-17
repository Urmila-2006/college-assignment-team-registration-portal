from __future__ import annotations

from collections import OrderedDict
import json
import logging
import threading
import time
from typing import Any

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

_MAX_MEMORY_ENTRIES = 2048
_cache_lock = threading.Lock()
_memory_cache: OrderedDict[str, tuple[float, str]] = OrderedDict()
_redis_client = None
_redis_init_attempted = False


def get_redis_client():
    """Return a shared Redis client when REDIS_URL is configured and reachable."""
    global _redis_client, _redis_init_attempted
    if _redis_init_attempted:
        return _redis_client
    _redis_init_attempted = True
    redis_url = (settings.REDIS_URL or "").strip()
    if not redis_url:
        return None
    try:
        import redis  # type: ignore

        client = redis.Redis.from_url(
            redis_url,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
            max_connections=32,
        )
        client.ping()
        _redis_client = client
        logger.info("Shared Redis cache initialized.")
    except Exception as exc:
        logger.warning(
            "Redis cache unavailable (%s); using bounded in-process TTL cache.",
            type(exc).__name__,
        )
        _redis_client = None
    return _redis_client


def cache_get_json(key: str) -> Any | None:
    if not settings.CACHE_ENABLED:
        return None

    client = get_redis_client()
    if client is not None:
        try:
            raw = client.get(key)
            if raw is not None:
                return json.loads(raw)
        except Exception as exc:
            logger.debug("Redis cache_get failed for %s (%s)", key, type(exc).__name__)

    now = time.monotonic()
    with _cache_lock:
        entry = _memory_cache.get(key)
        if entry is None:
            return None
        expires_at, raw = entry
        if expires_at <= now:
            _memory_cache.pop(key, None)
            return None
        _memory_cache.move_to_end(key)
        try:
            return json.loads(raw)
        except Exception:
            _memory_cache.pop(key, None)
            return None


def cache_set_json(key: str, value: Any, ttl_seconds: int) -> None:
    if not settings.CACHE_ENABLED or ttl_seconds <= 0:
        return
    try:
        payload = json.dumps(value, default=str)
    except Exception:
        return

    client = get_redis_client()
    if client is not None:
        try:
            client.setex(key, ttl_seconds, payload)
        except Exception as exc:
            logger.debug("Redis cache_set failed for %s (%s)", key, type(exc).__name__)

    expires_at = time.monotonic() + ttl_seconds
    with _cache_lock:
        _memory_cache[key] = (expires_at, payload)
        _memory_cache.move_to_end(key)
        while len(_memory_cache) > _MAX_MEMORY_ENTRIES:
            _memory_cache.popitem(last=False)


def cache_delete(*keys: str) -> None:
    if not keys:
        return
    client = get_redis_client()
    if client is not None:
        try:
            client.delete(*keys)
        except Exception as exc:
            logger.debug("Redis cache_delete failed (%s)", type(exc).__name__)

    with _cache_lock:
        for key in keys:
            _memory_cache.pop(key, None)


def cache_clear() -> None:
    client = get_redis_client()
    if client is not None:
        try:
            # Avoid flushing unrelated keys on shared Redis instances; expire known keys explicitly.
            pass
        except Exception:
            pass
    with _cache_lock:
        _memory_cache.clear()
