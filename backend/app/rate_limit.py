from __future__ import annotations

from datetime import datetime, timedelta, timezone
import logging
import threading
import time
from typing import Callable

from fastapi import HTTPException, Request, Response, status
from sqlalchemy import text

from app.config import get_settings
from app.database import SessionLocal

logger = logging.getLogger(__name__)
settings = get_settings()

_memory_lock = threading.Lock()
_memory_buckets: dict[str, tuple[float, int]] = {}
_redis_client = None
_redis_init_attempted = False


def _get_redis_client():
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
        )
        client.ping()
        _redis_client = client
        logger.info("Rate limiter using shared Redis backend.")
    except Exception as exc:
        logger.warning(
            "Redis rate limiter unavailable (%s); falling back to PostgreSQL shared buckets.",
            type(exc).__name__,
        )
        _redis_client = None
    return _redis_client


def _extract_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first_hop = forwarded.split(",")[0].strip()
        if first_hop:
            return first_hop
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _consume_redis(
    client, key: str, max_requests: int, window_seconds: int
) -> tuple[bool, int, int]:
    pipe = client.pipeline()
    pipe.incr(key)
    pipe.ttl(key)
    count, ttl = pipe.execute()
    if ttl is None or ttl < 0:
        client.expire(key, window_seconds)
        ttl = window_seconds
    remaining = max(0, max_requests - int(count))
    allowed = int(count) <= max_requests
    return allowed, remaining, max(1, int(ttl))


def _consume_postgres(
    key: str, max_requests: int, window_seconds: int
) -> tuple[bool, int, int]:
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=window_seconds)
    sql = text(
        """
        INSERT INTO rate_limit_buckets (bucket_key, window_start, count)
        VALUES (:key, :now, 1)
        ON CONFLICT (bucket_key) DO UPDATE SET
            count = CASE
                WHEN rate_limit_buckets.window_start <= :cutoff THEN 1
                ELSE rate_limit_buckets.count + 1
            END,
            window_start = CASE
                WHEN rate_limit_buckets.window_start <= :cutoff THEN :now
                ELSE rate_limit_buckets.window_start
            END
        RETURNING count, window_start
        """
    )
    with SessionLocal() as db:
        row = db.execute(sql, {"key": key, "now": now, "cutoff": cutoff}).one()
        db.commit()
    count = int(row[0])
    window_start: datetime = row[1]
    if window_start.tzinfo is None:
        window_start = window_start.replace(tzinfo=timezone.utc)
    elapsed = (now - window_start).total_seconds()
    retry_after = max(1, int(window_seconds - elapsed))
    remaining = max(0, max_requests - count)
    return count <= max_requests, remaining, retry_after


def _consume_memory(
    key: str, max_requests: int, window_seconds: int
) -> tuple[bool, int, int]:
    now = time.monotonic()
    with _memory_lock:
        window_start, count = _memory_buckets.get(key, (now, 0))
        if now - window_start >= window_seconds:
            window_start = now
            count = 1
        else:
            count += 1
        _memory_buckets[key] = (window_start, count)
        retry_after = max(1, int(window_seconds - (now - window_start)))
        remaining = max(0, max_requests - count)
        return count <= max_requests, remaining, retry_after


def check_rate_limit(
    request: Request,
    response: Response,
    scope: str,
    max_requests: int,
    window_seconds: int,
) -> None:
    if request.method == "OPTIONS" or not settings.RATE_LIMIT_ENABLED:
        return

    client_ip = _extract_client_ip(request)
    bucket_key = f"rl:{scope}:{client_ip}"

    allowed = True
    remaining = max_requests
    retry_after = window_seconds

    redis_client = _get_redis_client()
    if redis_client is not None:
        try:
            allowed, remaining, retry_after = _consume_redis(
                redis_client, bucket_key, max_requests, window_seconds
            )
        except Exception as exc:
            logger.warning("Redis rate limit check failed (%s); using DB fallback.", type(exc).__name__)
            redis_client = None

    if redis_client is None:
        try:
            allowed, remaining, retry_after = _consume_postgres(
                bucket_key, max_requests, window_seconds
            )
        except Exception as exc:
            logger.warning("PostgreSQL rate limit check failed (%s); using memory fallback.", type(exc).__name__)
            allowed, remaining, retry_after = _consume_memory(
                bucket_key, max_requests, window_seconds
            )

    headers = {
        "X-RateLimit-Limit": str(max_requests),
        "X-RateLimit-Remaining": str(remaining),
        "X-RateLimit-Reset": str(retry_after),
    }
    for header_name, header_val in headers.items():
        response.headers[header_name] = header_val

    if not allowed:
        headers["Retry-After"] = str(retry_after)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many requests. Please wait {retry_after} seconds and try again.",
            headers=headers,
        )


def rate_limit(scope: str, max_requests: int, window_seconds: int) -> Callable:
    def _dependency(request: Request, response: Response) -> None:
        check_rate_limit(request, response, scope, max_requests, window_seconds)

    return _dependency
