"""In-memory sliding window rate limiter middleware."""

import logging
import os
import time
from collections import defaultdict, deque
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger(__name__)

# Rate limits per window
_READ_LIMIT = 60  # requests per minute for GET/HEAD/OPTIONS
_WRITE_LIMIT = 10  # requests per minute for POST/PUT/PATCH/DELETE
_WINDOW_SECONDS = 60

# Write-heavy endpoint path patterns (rate limited more strictly)
_WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple in-memory sliding window rate limiter.

    - 60 requests per minute per IP for read endpoints (GET, HEAD, OPTIONS).
    - 10 requests per minute per IP for write endpoints (POST, PUT, PATCH, DELETE).
    - Returns 429 with a Retry-After header when exceeded.
    """

    def __init__(self, app):
        super().__init__(app)
        # Separate tracking for read vs write
        self._read_requests: dict[str, deque] = defaultdict(deque)
        self._write_requests: dict[str, deque] = defaultdict(deque)

    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP, respecting X-Forwarded-For behind proxies."""
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    def _is_rate_limited(self, timestamps: deque, limit: int, now: float) -> tuple[bool, int]:
        """Check if the request should be rate limited.

        Args:
            timestamps: Deque of request timestamps for this client.
            limit: Maximum allowed requests per window.
            now: Current timestamp.

        Returns:
            (is_limited, retry_after_seconds)
        """
        # Remove timestamps outside the window
        window_start = now - _WINDOW_SECONDS
        while timestamps and timestamps[0] < window_start:
            timestamps.popleft()

        if len(timestamps) >= limit:
            # Calculate when the oldest request in the window will expire
            oldest = timestamps[0]
            retry_after = int((oldest + _WINDOW_SECONDS) - now) + 1
            return True, max(retry_after, 1)

        # Record this request
        timestamps.append(now)
        return False, 0

    async def dispatch(self, request: Request, call_next: Callable):
        """Process the request through the rate limiter."""
        # Disable rate limiting entirely during tests
        if os.environ.get("TESTING") == "1":
            return await call_next(request)

        # Skip rate limiting for health checks
        if request.url.path in ("/health", "/docs", "/openapi.json", "/redoc"):
            return await call_next(request)

        client_ip = self._get_client_ip(request)
        now = time.time()
        method = request.method.upper()

        if method in _WRITE_METHODS:
            is_limited, retry_after = self._is_rate_limited(
                self._write_requests[client_ip], _WRITE_LIMIT, now
            )
        else:
            is_limited, retry_after = self._is_rate_limited(
                self._read_requests[client_ip], _READ_LIMIT, now
            )

        if is_limited:
            logger.warning(
                "[RateLimit] Rate limit exceeded for IP %s on %s %s",
                client_ip, method, request.url.path,
            )
            return JSONResponse(
                status_code=429,
                content={
                    "status": 429,
                    "message": f"Rate limit exceeded. Try again in {retry_after} seconds.",
                    "data": None,
                },
                headers={"Retry-After": str(retry_after)},
            )

        return await call_next(request)
