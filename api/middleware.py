"""Rate limiting and request logging middleware."""

from __future__ import annotations

import logging
import hashlib
import time
from collections import deque
import asyncio

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger(__name__)

_REDIS_RATE_LIMIT_SCRIPT = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
return {count, redis.call('TTL', KEYS[1])}
"""


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Shared Redis fixed-window rate limit with bounded local fallback."""

    def __init__(self, app, requests_per_minute: int = 60):
        super().__init__(app)
        self.rpm = requests_per_minute
        self.requests: dict[str, deque[float]] = {}
        self._lock = asyncio.Lock()
        self._checks = 0
        self._last_redis_warning = 0.0

    async def dispatch(self, request: Request, call_next) -> Response:
        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        redis_client = getattr(request.app.state, "rate_limit_redis", None)
        if redis_client is not None:
            window = int(time.time() // 60)
            client_hash = hashlib.sha256(client_ip.encode()).hexdigest()
            redis_key = f"multi-agent:rate-limit:{client_hash}:{window}"
            try:
                count, ttl = await asyncio.wait_for(
                    redis_client.eval(_REDIS_RATE_LIMIT_SCRIPT, 1, redis_key, 120),
                    timeout=0.1,
                )
            except Exception as exc:
                if now - self._last_redis_warning >= 60:
                    logger.warning("Shared rate limiter unavailable; using local limits: %s", type(exc).__name__)
                    self._last_redis_warning = now
            else:
                if count > self.rpm:
                    return Response(
                        content="Rate limit exceeded",
                        status_code=429,
                        headers={"Retry-After": str(max(1, ttl))},
                    )
                return await call_next(request)

        return await self._dispatch_local(client_ip, now, request, call_next)

    async def _dispatch_local(self, client_ip, now, request, call_next) -> Response:
        async with self._lock:
            self._checks += 1
            bucket = self.requests.setdefault(client_ip, deque())
            while bucket and now - bucket[0] >= 60:
                bucket.popleft()
            if len(bucket) >= self.rpm:
                return Response(content="Rate limit exceeded", status_code=429)
            bucket.append(now)
            # Bound memory under IP churn and periodically reclaim idle clients.
            if self._checks % 256 == 0:
                stale = [ip for ip, times in self.requests.items() if not times or now - times[-1] >= 60]
                for ip in stale:
                    self.requests.pop(ip, None)
                if len(self.requests) > 10_000:
                    oldest = sorted(self.requests, key=lambda ip: self.requests[ip][-1])[: len(self.requests) - 10_000]
                    for ip in oldest:
                        self.requests.pop(ip, None)
        return await call_next(request)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log request method, path, status, and duration."""

    async def dispatch(self, request: Request, call_next) -> Response:
        start = time.time()
        response = await call_next(request)
        duration = time.time() - start
        logger.info(
            "%s %s %d %.3fs",
            request.method,
            request.url.path,
            response.status_code,
            duration,
        )
        response.headers["X-Process-Time"] = f"{duration:.3f}"
        return response
