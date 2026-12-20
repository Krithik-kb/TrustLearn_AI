"""Lightweight, thread-safe in-memory sliding-window rate limiter (stdlib-only).

Designed for single-node TrustLearn deployments without external Redis/cloud dependencies.
"""

from collections import deque
import ipaddress
import math
import os
import threading
import time
from typing import Deque, Dict, Optional

from fastapi import HTTPException, Request, status


class SlidingWindowRateLimiter:
    """Thread-safe per-key sliding-window rate limiter."""

    def __init__(
        self,
        env_var_limit: str,
        default_limit: int,
        window_seconds: int = 60,
    ) -> None:
        self._env_var_limit = env_var_limit
        self._default_limit = default_limit
        self._window_seconds = window_seconds
        self._lock = threading.Lock()
        self._hits: Dict[str, Deque[float]] = {}

    def get_limit(self) -> int:
        raw = os.getenv(self._env_var_limit, "").strip()
        if raw:
            try:
                val = int(raw)
                return max(1, val)
            except ValueError:
                pass
        return self._default_limit

    def ensure_allowed(self, key: str) -> None:
        """Raise HTTP 429 if `key` has already reached the window limit."""
        limit = self.get_limit()
        now = time.monotonic()
        cutoff = now - self._window_seconds

        with self._lock:
            bucket = self._hits.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= limit:
                oldest = bucket[0]
                retry_after = max(1, int(math.ceil(self._window_seconds - (now - oldest))))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please wait before retrying.",
                    headers={"Retry-After": str(retry_after)},
                )

    def record(self, key: str) -> None:
        """Record a hit timestamp for `key`."""
        now = time.monotonic()
        cutoff = now - self._window_seconds
        with self._lock:
            bucket = self._hits.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            bucket.append(now)

    def clear_key(self, key: str) -> None:
        """Clear recorded hits for a specific `key` (e.g., after valid authentication)."""
        with self._lock:
            self._hits.pop(key, None)

    def check(self, key: str) -> None:
        """Record a hit for `key` or raise HTTP 429 if the window limit is exceeded."""
        self.ensure_allowed(key)
        self.record(key)

    def reset(self) -> None:
        """Clear all recorded rate-limit buckets (used in tests)."""
        with self._lock:
            self._hits.clear()


_DEFAULT_TRUSTED_PROXY_NETWORKS = (
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
)


def _is_trusted_proxy_ip(peer_ip: str) -> bool:
    """Return True if peer_ip belongs to configured TRUSTLEARN_TRUSTED_PROXY_IPS or private/loopback networks."""
    try:
        addr = ipaddress.ip_address(peer_ip.strip())
    except ValueError:
        return False

    configured = os.getenv("TRUSTLEARN_TRUSTED_PROXY_IPS", "").strip()
    if configured:
        for item in configured.split(","):
            token = item.strip()
            if not token:
                continue
            try:
                if "/" in token:
                    if addr in ipaddress.ip_network(token, strict=False):
                        return True
                elif addr == ipaddress.ip_address(token):
                    return True
            except ValueError:
                continue
        return False

    return any(addr in net for net in _DEFAULT_TRUSTED_PROXY_NETWORKS)


def get_client_ip(request: Optional[Request]) -> str:
    """Extract client IP, trusting proxy headers only when enabled and peer is a trusted proxy."""
    if request is None:
        return "unknown"
    peer_ip = request.client.host if (request.client and request.client.host) else "unknown"
    trust_proxy = os.getenv("TRUSTLEARN_TRUST_PROXY_HEADERS", "false").strip().lower() in {
        "1",
        "true",
        "yes",
    }
    if trust_proxy and _is_trusted_proxy_ip(peer_ip):
        x_real_ip = request.headers.get("x-real-ip", "").strip()
        if x_real_ip:
            return x_real_ip
        xff = request.headers.get("x-forwarded-for", "").strip()
        if xff:
            parts = [p.strip() for p in xff.split(",") if p.strip()]
            # Walk right-to-left to pick the first hop not itself a trusted proxy
            for candidate in reversed(parts):
                if not _is_trusted_proxy_ip(candidate):
                    return candidate
            if parts:
                return parts[0]
    return peer_ip


login_rate_limiter = SlidingWindowRateLimiter(
    env_var_limit="TRUSTLEARN_LOGIN_RATE_LIMIT",
    default_limit=10,
    window_seconds=60,
)

url_verify_rate_limiter = SlidingWindowRateLimiter(
    env_var_limit="TRUSTLEARN_URL_VERIFY_RATE_LIMIT",
    default_limit=20,
    window_seconds=60,
)

verify_rate_limiter = SlidingWindowRateLimiter(
    env_var_limit="TRUSTLEARN_VERIFY_RATE_LIMIT",
    default_limit=60,
    window_seconds=60,
)

document_verify_rate_limiter = SlidingWindowRateLimiter(
    env_var_limit="TRUSTLEARN_DOCUMENT_VERIFY_RATE_LIMIT",
    default_limit=20,
    window_seconds=60,
)
