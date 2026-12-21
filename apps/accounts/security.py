"""Simple brute-force protection for the login form (per username and per IP)."""
from django.core.cache import cache

MAX_FAILURES = 5
LOCK_SECONDS = 5 * 60


def _keys(username, ip):
    return [f"login-fail:user:{(username or '').lower()}", f"login-fail:ip:{ip}"]


def is_locked(username, ip):
    return any((cache.get(key) or 0) >= MAX_FAILURES for key in _keys(username, ip))


def register_failure(username, ip):
    for key in _keys(username, ip):
        cache.add(key, 0, LOCK_SECONDS)
        try:
            cache.incr(key)
        except ValueError:
            cache.set(key, 1, LOCK_SECONDS)


def reset_failures(username, ip):
    cache.delete_many(_keys(username, ip))
