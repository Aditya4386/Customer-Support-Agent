"""Authentication and user profile views."""
from django.contrib.auth import get_user_model
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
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

User = get_user_model()


class RegisterView(APIView):
    """POST /api/auth/register/ - Register a new user and return JWT tokens."""

    permission_classes = [AllowAny]
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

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
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        return Response(
            {
                "user": UserSerializer(data["user"]).data,
                "access": data["access"],
                "refresh": data["refresh"],
            },
            status=status.HTTP_200_OK,
        )


class ThrottledTokenRefreshView(TokenRefreshView):
    """POST /api/auth/refresh/ - Refresh an access token using a refresh token."""

    permission_classes = [AllowAny]
    throttle_classes = [AuthRateThrottle]


class MeView(APIView):
    """GET/PATCH /api/auth/me/ - Retrieve or update the authenticated user's profile."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data, status=status.HTTP_200_OK)

    def patch(self, request):
        serializer = UserUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(request.user).data, status=status.HTTP_200_OK)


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
