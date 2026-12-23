"""Rate throttling classes for authentication endpoints."""
from rest_framework.throttling import AnonRateThrottle


class AuthRateThrottle(AnonRateThrottle):
    """Stricter rate limit for register/login/refresh endpoints."""

    scope = "auth"
