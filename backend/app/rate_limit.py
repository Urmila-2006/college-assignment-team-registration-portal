from __future__ import annotations

from datetime import datetime, timedelta, timezone
import logging
import threading
import time
from typing import Callable, Literal

from fastapi import HTTPException, Request, Response, status
from sqlalchemy import text

from app.cache import get_redis_client
from app.config import get_settings
from app.database import SessionLocal
from app.security import ACCESS_COOKIE_NAME, decode_access_token

logger = logging.getLogger(__name__)
settings = get_settings()

_MAX_MEMORY_BUCKETS = 10000
_memory_lock = threading.Lock()
_memory_buckets: dict[str, tuple[float, int, int]] = {}
_memory_ops = 0

RateLimitKeyBy = Literal["user_or_ip", "ip"]


def _extract_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first_hop = forwarded.split(",")[0].strip()
        if first_hop:
            return first_hop
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _extract_user_identity(request: Request) -> str | None:
    token: str | None = None
    auth_header = request.headers.get("authorization")
    if auth_header:
        parts = auth_header.strip().split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer":
            val = parts[1].strip()
            if val and val.lower() not in ("null", "undefined", "none"):
                token = val
    if not token:
        cookie_val = request.cookies.get(ACCESS_COOKIE_NAME)
        if cookie_val and cookie_val.strip():
            token = cookie_val.strip()
    if not token:
        return None
    try:
        payload = decode_access_token(token)
        role = str(payload.get("role") or "").strip()
        sub = str(payload.get("sub") or "").strip()
        if role and sub:
            return f"{role}:{sub}"
    except Exception:
        return None
    return None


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


def _prune_memory_unlocked(now: float) -> None:
    expired = [
        k for k, (start, win, _count) in _memory_buckets.items() if now - start >= win
    ]
    for k in expired:
        _memory_buckets.pop(k, None)
    if len(_memory_buckets) > _MAX_MEMORY_BUCKETS:
        overflow = len(_memory_buckets) - _MAX_MEMORY_BUCKETS
        oldest = sorted(_memory_buckets.items(), key=lambda kv: kv[1][0])[:overflow]
        for k, _ in oldest:
            _memory_buckets.pop(k, None)


def _consume_memory(
    key: str, max_requests: int, window_seconds: int
) -> tuple[bool, int, int]:
    global _memory_ops
    now = time.monotonic()
    with _memory_lock:
        _memory_ops += 1
        if _memory_ops >= 256 or len(_memory_buckets) > _MAX_MEMORY_BUCKETS:
            _prune_memory_unlocked(now)
            _memory_ops = 0

        entry = _memory_buckets.get(key)
        if entry is None or (now - entry[0] >= window_seconds):
            window_start = now
            count = 1
        else:
            window_start, _win, prev_count = entry
            count = prev_count + 1
        _memory_buckets[key] = (window_start, window_seconds, count)
        retry_after = max(1, int(window_seconds - (now - window_start)))
        remaining = max(0, max_requests - count)
        return count <= max_requests, remaining, retry_after


def _consume_bucket(
    bucket_key: str, max_requests: int, window_seconds: int
) -> tuple[bool, int, int]:
    mode = (settings.RATE_LIMIT_BACKEND or "auto").strip().lower()
    if mode in ("auto", "redis"):
        redis_client = get_redis_client()
        if redis_client is not None:
            try:
                return _consume_redis(
                    redis_client, bucket_key, max_requests, window_seconds
                )
            except Exception as exc:
                logger.warning(
                    "Redis rate limit check failed (%s); falling back.",
                    type(exc).__name__,
                )

    use_pg = mode == "postgres" or (mode == "auto" and settings.WEB_CONCURRENCY > 1)
    if use_pg:
        try:
            return _consume_postgres(bucket_key, max_requests, window_seconds)
        except Exception as exc:
            logger.warning(
                "PostgreSQL rate limit check failed (%s); using memory fallback.",
                type(exc).__name__,
            )

    return _consume_memory(bucket_key, max_requests, window_seconds)


def enforce_rate_limit_key(
    response: Response,
    *,
    bucket_key: str,
    max_requests: int,
    window_seconds: int,
    detail: str | None = None,
    request: Request | None = None,
) -> None:
    if not settings.RATE_LIMIT_ENABLED or max_requests <= 0:
        return

    allowed, remaining, retry_after = _consume_bucket(
        bucket_key, max_requests, window_seconds
    )

    headers = {
        "X-RateLimit-Limit": str(max_requests),
        "X-RateLimit-Remaining": str(remaining),
        "X-RateLimit-Reset": str(retry_after),
    }
    for header_name, header_val in headers.items():
        response.headers[header_name] = header_val
    if request is not None:
        request.state.rate_limit_headers = headers

    if not allowed:
        headers["Retry-After"] = str(retry_after)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=detail
            or f"Too many requests. Please wait {retry_after} seconds and try again.",
            headers=headers,
        )


def check_rate_limit(
    request: Request,
    response: Response,
    scope: str,
    max_requests: int,
    window_seconds: int,
    key_by: RateLimitKeyBy = "user_or_ip",
) -> None:
    if request.method == "OPTIONS" or not settings.RATE_LIMIT_ENABLED:
        return

    principal = _extract_user_identity(request) if key_by == "user_or_ip" else None
    client_key = principal or f"ip:{_extract_client_ip(request)}"
    bucket_key = f"rl:{scope}:{client_key}"
    enforce_rate_limit_key(
        response,
        bucket_key=bucket_key,
        max_requests=max_requests,
        window_seconds=window_seconds,
        request=request,
    )


def check_student_login_account_rate_limit(
    request: Request, response: Response, registration_number: str
) -> None:
    if not settings.RATE_LIMIT_ENABLED:
        return
    ip = _extract_client_ip(request)
    reg = registration_number.strip().upper()
    enforce_rate_limit_key(
        response,
        bucket_key=f"rl:student_login_acct:{ip}:{reg}",
        max_requests=settings.RATE_LIMIT_STUDENT_LOGIN_PER_MIN,
        window_seconds=60,
        detail=(
            "Too many login attempts for this registration number. "
            "Please wait before trying again."
        ),
        request=request,
    )


def rate_limit(
    scope: str,
    max_requests: int,
    window_seconds: int,
    *,
    key_by: RateLimitKeyBy = "user_or_ip",
) -> Callable:
    def _dependency(request: Request, response: Response) -> None:
        check_rate_limit(
            request,
            response,
            scope,
            max_requests,
            window_seconds,
            key_by=key_by,
        )

    return _dependency


def clear_memory_rate_limits() -> None:
    with _memory_lock:
        _memory_buckets.clear()
