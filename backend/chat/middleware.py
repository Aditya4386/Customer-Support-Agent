"""JWT authentication middleware for Django Channels WebSockets."""
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.tokens import AccessToken

User = get_user_model()


@database_sync_to_async
def _get_user_from_token(token_str: str):
    try:
        access_token = AccessToken(token_str)
        user_id = access_token.get("user_id")
        if not user_id:
            return AnonymousUser()
        user = User.objects.get(id=user_id, is_active=True)
        return user
    except (InvalidToken, TokenError, User.DoesNotExist, ValueError):
        return AnonymousUser()


def _extract_token(scope) -> str | None:
    # 1. Query string: ws://host/ws/chat/<id>/?token=<jwt>
    query_string = scope.get("query_string", b"").decode("utf-8")
    params = parse_qs(query_string)
    tokens = params.get("token")
    if tokens and tokens[0]:
        return tokens[0].strip()

    # 2. Authorization header fallback: Authorization: Bearer <jwt>
    headers = dict(scope.get("headers", []))
    auth_header = headers.get(b"authorization", b"").decode("utf-8")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()

    return None


class JWTAuthMiddleware(BaseMiddleware):
    """Populate scope['user'] from a SimpleJWT access token."""

    async def __call__(self, scope, receive, send):
        token = _extract_token(scope)
        if token:
            scope["user"] = await _get_user_from_token(token)
        else:
            scope["user"] = AnonymousUser()
        return await super().__call__(scope, receive, send)


def JWTAuthMiddlewareStack(inner):
    return JWTAuthMiddleware(inner)
