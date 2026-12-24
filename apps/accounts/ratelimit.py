"""Redis/Cache-backed login rate-limiting to mitigate credential stuffing and brute force."""

import hashlib

from django.conf import settings
from django.core.cache import cache


def _max_attempts() -> int:
    return int(getattr(settings, "LOGIN_RATE_LIMIT_MAX_ATTEMPTS", 5))


def _window_seconds() -> int:
    return int(getattr(settings, "LOGIN_RATE_LIMIT_WINDOW_SECONDS", 300))


def _hash_key(value: str) -> str:
    return hashlib.sha256(value.strip().lower().encode("utf-8")).hexdigest()[:24]


def _ip_key(client_ip: str) -> str:
    return f"ratelimit:login:ip:{_hash_key(client_ip or 'unknown')}"


def _account_key(identifier: str) -> str:
    return f"ratelimit:login:acct:{_hash_key(identifier or 'empty')}"


def _increment_counter(key: str, ttl: int) -> int:
    """Atomically increment a cache counter while preserving its initial TTL."""
    if cache.add(key, 1, timeout=ttl):
        return 1
    try:
        return int(cache.incr(key))
    except ValueError:
        cache.set(key, 1, timeout=ttl)
        return 1


def is_login_rate_limited(*, client_ip: str, identifier: str) -> bool:
    """Return True if either client IP or target account exceeded failed login threshold."""
    limit = _max_attempts()
    ip_count = int(cache.get(_ip_key(client_ip), 0) or 0)
    acct_count = int(cache.get(_account_key(identifier), 0) or 0) if identifier else 0
    return ip_count >= limit or acct_count >= limit


def record_login_failure(*, client_ip: str, identifier: str) -> tuple[int, int]:
    """Increment both IP and account failure counters; return (ip_count, acct_count)."""
    ttl = _window_seconds()
    ip_count = _increment_counter(_ip_key(client_ip), ttl)
    acct_count = _increment_counter(_account_key(identifier), ttl) if identifier else 0
    return ip_count, acct_count


def reset_login_failures(*, identifier: str) -> None:
    """Clear the account failure counter upon successful authentication."""
    if identifier:
        cache.delete(_account_key(identifier))
