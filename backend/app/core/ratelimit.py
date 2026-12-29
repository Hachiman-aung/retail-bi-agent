"""Tiny in-memory sliding-window rate limiter (per client IP).

Good enough for a single-process demo. For production use a shared store (e.g. Redis)
or an API gateway.
"""
import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.config import get_settings
from app.core.errors import AppError

_hits: dict[str, deque[float]] = defaultdict(deque)


def reset_rate_limiter() -> None:
    _hits.clear()


def assistant_rate_limit(request: Request) -> None:
    limit = get_settings().assistant_rate_limit_per_minute
    client = request.client.host if request.client else "unknown"
    now = time.monotonic()
    window = _hits[client]
    while window and now - window[0] > 60:
        window.popleft()
    if len(window) >= limit:
        raise AppError(429, "rate_limited", "Too many questions. Please wait a minute and try again.")
    window.append(now)
