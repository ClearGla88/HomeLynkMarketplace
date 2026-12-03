"""Sliding-window rate limiting.

Counters live in this process's memory, which is right for a single server process.
If you run several processes or servers, put a shared limit in front as well (your
reverse proxy, load balancer or CDN), or each process enforces its own copy.

Behind a reverse proxy, start uvicorn with ``--proxy-headers --forwarded-allow-ips``
so ``request.client.host`` is the visitor's address, not the proxy's. On Render,
see ``client_ip`` below: the limits use Cloudflare's CF-Connecting-IP instead.
"""

from __future__ import annotations

import ipaddress
import math
import threading
import time
from collections import deque

from fastapi import Depends, HTTPException, Request, status

from models import User
from security import get_current_user
from settings import settings


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[tuple[str, str], deque[float]] = {}
        self._lock = threading.Lock()
        self._last_sweep = time.monotonic()

    def _trim(self, q: deque[float], now: float, window: float) -> None:
        while q and q[0] <= now - window:
            q.popleft()

    def hit(self, bucket: str, key: str, limit: int, window: float) -> tuple[bool, int]:
        """Record an attempt. Returns (allowed, seconds until the next attempt is allowed)."""
        now = time.monotonic()
        with self._lock:
            q = self._hits.setdefault((bucket, key), deque())
            self._trim(q, now, window)
            if len(q) >= limit:
                return False, max(1, math.ceil(q[0] + window - now))
            q.append(now)
            self._sweep(now)
            return True, 0

    def count(self, bucket: str, key: str, window: float) -> int:
        now = time.monotonic()
        with self._lock:
            q = self._hits.get((bucket, key))
            if not q:
                return 0
            self._trim(q, now, window)
            return len(q)

    def retry_after(self, bucket: str, key: str, window: float) -> int:
        now = time.monotonic()
        with self._lock:
            q = self._hits.get((bucket, key))
            if not q:
                return 0
            return max(1, math.ceil(q[0] + window - now))

    def clear(self, bucket: str, key: str) -> None:
        with self._lock:
            self._hits.pop((bucket, key), None)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def _sweep(self, now: float) -> None:
        # Drop keys that have gone quiet, at most once a minute. Windows here are at most a day.
        if now - self._last_sweep < 60:
            return
        self._last_sweep = now
        for key in [k for k, q in self._hits.items() if not q or q[-1] < now - 86_400]:
            del self._hits[key]


limiter = RateLimiter()


# Every public request to a Render web service passes through Cloudflare, which sets
# CF-Connecting-IP to the address it saw and overwrites any value the caller sent.
# X-Forwarded-For can't be trusted there: Render appends to whatever the caller sent,
# so its left-most entry, which uvicorn --proxy-headers reports as request.client.host,
# is the caller's choice. https://render.com/articles/host-pocketbase-on-render
RENDER_CLIENT_IP_HEADER = "cf-connecting-ip"


def client_ip(request: Request) -> str:
    """The visitor's address for per-IP limits."""
    if settings.on_render:
        value = request.headers.get(RENDER_CLIENT_IP_HEADER, "").strip()
        try:
            return str(ipaddress.ip_address(value))
        except ValueError:
            pass  # not through Cloudflare (a private-network call): fall back
    return request.client.host if request.client else "unknown"


def wait_phrase(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds} second{'s' if seconds != 1 else ''}"
    minutes = math.ceil(seconds / 60)
    return f"{minutes} minute{'s' if minutes != 1 else ''}"


def too_many(retry_after: int, message: str | None = None) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=message or f"Too many requests. Try again in {wait_phrase(retry_after)}.",
        headers={"Retry-After": str(retry_after)},
    )


def enforce(bucket: str, key: str, limit: int, window: float, message: str | None = None) -> None:
    if not settings.rate_limits_enabled:
        return
    allowed, retry_after = limiter.hit(bucket, key, limit, window)
    if not allowed:
        raise too_many(retry_after, message)


def limit_by_ip(bucket: str, limit: int, window: float):
    """Dependency: at most `limit` requests per `window` seconds from one IP address."""

    def dependency(request: Request) -> None:
        enforce(bucket, client_ip(request), limit, window)

    return Depends(dependency)


def limit_by_user(bucket: str, limit: int, window: float):
    """Dependency: at most `limit` requests per `window` seconds from one signed-in user."""

    def dependency(user: User = Depends(get_current_user)) -> None:
        enforce(bucket, str(user.id), limit, window)

    return Depends(dependency)
