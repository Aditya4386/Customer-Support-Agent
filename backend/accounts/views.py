"""Authentication, logout, account deletion, and user profile views."""
import hashlib
import logging

from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from .permissions import IsAdminRole
from .serializers import (
    LoginSerializer,
    RegisterSerializer,
    UserSerializer,
    UserUpdateSerializer,
)
from .throttles import AuthRateThrottle

logger = logging.getLogger(__name__)
User = get_user_model()

LOGIN_MAX_FAILED_ATTEMPTS = 5
LOGIN_LOCKOUT_SECONDS = 15 * 60


def _login_fail_key(email: str) -> str:
    digest = hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()[:32]
    return f"login_fail:{digest}"


def _email_hint(email: str) -> str:
    return hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()[:10]


class RegisterView(APIView):
    """POST /api/auth/register/ - Register a new customer user and return JWT tokens."""

    permission_classes = [AllowAny]
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        logger.info("auth.register user_id=%s role=%s", user.id, user.role)
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "user": UserSerializer(user).data,
                "access": str(refresh.access_token),
                "refresh": str(refresh),
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    """POST /api/auth/login/ - Authenticate with email/password and return JWT tokens."""

    permission_classes = [AllowAny]
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        raw_email = str(request.data.get("email", "")).strip().lower()
        fail_key = _login_fail_key(raw_email) if raw_email else None

        if fail_key and cache.get(fail_key, 0) >= LOGIN_MAX_FAILED_ATTEMPTS:
            logger.warning("auth.login_locked email_hash=%s", _email_hint(raw_email))
            return Response(
                {"detail": "Too many failed login attempts. Please try again in 15 minutes."},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        serializer = LoginSerializer(data=request.data, context={"request": request})
        if not serializer.is_valid():
            if fail_key:
                attempts = cache.get(fail_key, 0) + 1
                cache.set(fail_key, attempts, timeout=LOGIN_LOCKOUT_SECONDS)
                logger.warning(
                    "auth.login_failed email_hash=%s attempts=%s",
                    _email_hint(raw_email),
                    attempts,
                )
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        if fail_key:
            cache.delete(fail_key)

        data = serializer.validated_data
        logger.info("auth.login_success user_id=%s role=%s", data["user"].id, data["user"].role)
        return Response(
            {
                "user": UserSerializer(data["user"]).data,
                "access": data["access"],
                "refresh": data["refresh"],
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    """POST /api/auth/logout/ - Blacklist the user's refresh token to end the session."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get("refresh")
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except TokenError:
                return Response(
                    {"detail": "Invalid or expired refresh token."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        logger.info("auth.logout user_id=%s", request.user.id)
        return Response({"detail": "Logged out successfully."}, status=status.HTTP_200_OK)


class ThrottledTokenRefreshView(TokenRefreshView):
    """POST /api/auth/refresh/ - Refresh an access token using a refresh token."""

    permission_classes = [AllowAny]
    throttle_classes = [AuthRateThrottle]


class MeView(APIView):
    """GET/PATCH/DELETE /api/auth/me/ - Retrieve, update, or delete the authenticated user."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data, status=status.HTTP_200_OK)

    def patch(self, request):
        serializer = UserUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(request.user).data, status=status.HTTP_200_OK)

    def delete(self, request):
        password = request.data.get("password", "")
        if not password or not request.user.check_password(password):
            return Response(
                {"detail": "Please provide your current password to delete your account."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user_id = request.user.id
        # Blacklist and remove all issued refresh tokens before deleting the account.
        outstanding = OutstandingToken.objects.filter(user_id=user_id)
        for token_obj in outstanding:
            BlacklistedToken.objects.get_or_create(token=token_obj)
        outstanding.delete()

        # Cascades ChatSession and Message rows owned by this user.
        request.user.delete()
        logger.info("auth.account_deleted user_id=%s", user_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AgentListView(generics.ListAPIView):
    """GET /api/auth/agents/ - List admin support agents (filterable by ?is_online=true)."""

    serializer_class = UserSerializer
    permission_classes = [IsAdminRole]

    def get_queryset(self):
        queryset = User.objects.filter(role=User.Role.ADMIN).order_by("-is_online", "first_name", "email")
        is_online = self.request.query_params.get("is_online")
        if is_online is not None:
            queryset = queryset.filter(is_online=is_online.lower() in {"1", "true", "yes"})
        return queryset
