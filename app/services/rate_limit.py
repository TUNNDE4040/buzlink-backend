from collections import defaultdict, deque
from threading import Lock
from time import time, time_ns
from typing import Deque

from fastapi import HTTPException

from app.core.config import settings

try:
    from redis import Redis
    from redis.exceptions import RedisError
except ImportError:  # pragma: no cover - optional dependency fallback
    Redis = None
    RedisError = Exception

_rate_limit_lock = Lock()
_request_store: dict[str, Deque[float]] = defaultdict(deque)
_redis_client = None


def _client_ip(forwarded_for: str | None, fallback_ip: str | None) -> str:
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return fallback_ip or "unknown"


def _redis_key(bucket: str, ip: str) -> str:
    return f"{settings.AUTH_RATE_LIMIT_REDIS_PREFIX}:{bucket}:{ip}"


def _get_redis_client():
    global _redis_client
    if _redis_client is not None:
        return _redis_client

    if not settings.REDIS_URL or Redis is None:
        return None

    _redis_client = Redis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis_client


def _enforce_redis_limit(key: str, window_seconds: int, max_requests: int) -> bool:
    client = _get_redis_client()
    if client is None:
        return False

    try:
        with client.pipeline() as pipe:
            now = int(time())
            window_start = now - window_seconds
            pipe.zremrangebyscore(key, 0, window_start)
            pipe.zcard(key)
            _, current_count = pipe.execute()

            if current_count >= max_requests:
                return True

            pipe.zadd(key, {f"{now}:{time_ns()}": now})
            pipe.expire(key, window_seconds + 5)
            pipe.execute()
            return False
    except RedisError:
        # Graceful fallback to in-memory limiter when Redis is unavailable.
        return False


def enforce_auth_rate_limit(
    forwarded_for: str | None,
    fallback_ip: str | None,
    bucket: str,
) -> None:
    now = time()
    window_seconds = settings.AUTH_RATE_LIMIT_WINDOW_SECONDS
    max_requests = settings.AUTH_RATE_LIMIT_MAX_REQUESTS
    ip = _client_ip(forwarded_for, fallback_ip)
    key = f"{bucket}:{ip}"
    window_start = now - window_seconds

    if _enforce_redis_limit(_redis_key(bucket, ip), window_seconds, max_requests):
        raise HTTPException(status_code=429, detail="Too many requests. Try again later.")

    with _rate_limit_lock:
        entries = _request_store[key]
        while entries and entries[0] < window_start:
            entries.popleft()

        if len(entries) >= max_requests:
            raise HTTPException(status_code=429, detail="Too many requests. Try again later.")

        entries.append(now)


def clear_rate_limit_store() -> None:
    with _rate_limit_lock:
        _request_store.clear()

    client = _get_redis_client()
    if client is not None:
        try:
            keys = client.keys(f"{settings.AUTH_RATE_LIMIT_REDIS_PREFIX}:*")
            if keys:
                client.delete(*keys)
        except RedisError:
            pass
