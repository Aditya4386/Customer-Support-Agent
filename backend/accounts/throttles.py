"""Rate throttling classes for authentication and AI message endpoints."""
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class AuthRateThrottle(AnonRateThrottle):
    """Stricter rate limit for register/login/refresh endpoints."""

    scope = "auth"


class AIMessageRateThrottle(UserRateThrottle):
    """Per-user rate limit for endpoints that invoke the Gemini AI agent."""

    scope = "ai"
