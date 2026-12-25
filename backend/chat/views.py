"""REST API views for user and admin chat endpoints."""
from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminRole
from accounts.throttles import AIMessageRateThrottle

from .models import ChatSession
from .serializers import (
    AssignAgentSerializer,
    ChatSessionDetailSerializer,
    ChatSessionSerializer,
    CreateMessageSerializer,
    CreateSessionSerializer,
    HandoffRequestSerializer,
    MessageSerializer,
)
from .services import (
    assign_agent_to_session,
    broadcast_to_admins,
    process_incoming_message,
    resolve_session,
    trigger_handoff,
)

User = get_user_model()


def _base_session_queryset():
    return (
        ChatSession.objects.select_related("user", "agent")
        .annotate(annotated_message_count=Count("messages"))
        .order_by("-updated_at")
    )


# ---------------------------------------------------------------------------
# User Chat Endpoints (/api/chat/...)
# ---------------------------------------------------------------------------


class UserSessionListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/chat/sessions/ - List the authenticated user's chat sessions (paginated).
    POST /api/chat/sessions/ - Create a new chat session (optionally with initial_message).
    """

    serializer_class = ChatSessionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _base_session_queryset().filter(user=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = CreateSessionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        title = serializer.validated_data.get("title") or "New Support Chat"
        initial_message = serializer.validated_data.get("initial_message", "")

        session = ChatSession.objects.create(
            user=request.user,
            title=title,
            status=ChatSession.Status.ACTIVE,
            is_ai_handled=True,
        )

        if initial_message:
            result = process_incoming_message(
                session=session,
                sender=request.user,
                content=initial_message,
            )
            session.refresh_from_db()
            session_detail = ChatSessionDetailSerializer(session).data
            first_msg = result.get("ai_reply") or result.get("message")
        else:
            session_detail = ChatSessionDetailSerializer(session).data
            first_msg = None

        broadcast_to_admins(
            "session_status_changed",
            {
                "session_id": str(session.id),
                "status": session.status,
                "is_ai_handled": session.is_ai_handled,
                "event": "session_created",
                "session": ChatSessionSerializer(session).data,
            },
        )
        # Include both top-level session fields and nested `session`/`message` for client compatibility.
        return Response(
            {
                **session_detail,
                "session": session_detail,
                "message": first_msg,
            },
            status=status.HTTP_201_CREATED,
        )


class UserSessionDetailView(APIView):
    """GET /api/chat/sessions/{id}/ - Retrieve a session with its messages."""

    permission_classes = [IsAuthenticated]

    def get(self, request, session_id):
        session = get_object_or_404(
            ChatSession.objects.select_related("user", "agent").prefetch_related("messages__sender"),
            id=session_id,
        )
        if not (request.user.is_admin_role or session.user_id == request.user.id):
            return Response(
                {"detail": "You do not have permission to view this chat session."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return Response(
            ChatSessionDetailSerializer(
                session, context={"is_admin": request.user.is_admin_role}
            ).data,
            status=status.HTTP_200_OK,
        )


class UserMessageCreateView(APIView):
    """
    POST /api/chat/sessions/{id}/messages/ - Send a message in a session.
    If AI is active and sender is the customer, automatically generates and broadcasts an AI reply.
    """

    permission_classes = [IsAuthenticated]
    throttle_classes = [AIMessageRateThrottle]

    def post(self, request, session_id):
        session = get_object_or_404(ChatSession.objects.select_related("user", "agent"), id=session_id)
        if not (request.user.is_admin_role or session.user_id == request.user.id):
            return Response(
                {"detail": "You do not have permission to send messages in this session."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = CreateMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = process_incoming_message(
            session=session,
            sender=request.user,
            content=serializer.validated_data["content"],
            message_type=serializer.validated_data["message_type"],
            metadata=serializer.validated_data["metadata"],
        )
        return Response(result, status=status.HTTP_201_CREATED)


class UserHandoffView(APIView):
    """POST /api/chat/sessions/{id}/handoff/ - Request a human support agent."""

    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):
        session = get_object_or_404(ChatSession.objects.select_related("user", "agent"), id=session_id)
        if not (request.user.is_admin_role or session.user_id == request.user.id):
            return Response(
                {"detail": "You do not have permission to request handoff for this session."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = HandoffRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = serializer.validated_data.get("reason") or "user_requested_human"

        handoff_msg, handoff_data = trigger_handoff(
            session=session,
            requested_by=request.user,
            reason=reason,
        )
        return Response(
            {
                "session": ChatSessionSerializer(session).data,
                "handoff_message": handoff_data,
                "message": handoff_data,
            },
            status=status.HTTP_200_OK,
        )


# ---------------------------------------------------------------------------
# Admin Chat Endpoints (/api/admin/chat/...)
# ---------------------------------------------------------------------------


class AdminSessionListView(generics.ListAPIView):
    """
    GET /api/admin/chat/sessions/ - List all chat sessions with optional filters:
      - ?status=waiting|active|resolved|closed
      - ?is_ai_handled=true|false
      - ?agent=<user_id>
      - ?unassigned=true
      - ?user=<user_id>
    """

    serializer_class = ChatSessionSerializer
    permission_classes = [IsAdminRole]

    def get_queryset(self):
        queryset = _base_session_queryset()
        params = self.request.query_params

        status_filter = params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        is_ai = params.get("is_ai_handled")
        if is_ai is not None:
            queryset = queryset.filter(is_ai_handled=is_ai.lower() in {"1", "true", "yes"})

        agent_id = params.get("agent")
        if agent_id:
            queryset = queryset.filter(agent_id=agent_id)

        unassigned = params.get("unassigned")
        if unassigned and unassigned.lower() in {"1", "true", "yes"}:
            queryset = queryset.filter(agent__isnull=True)

        user_id = params.get("user")
        if user_id:
            queryset = queryset.filter(user_id=user_id)

        search = params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search)
                | Q(user__email__icontains=search)
                | Q(user__first_name__icontains=search)
                | Q(user__last_name__icontains=search)
                | Q(messages__content__icontains=search)
            ).distinct()

        return queryset


class AdminSessionDetailView(APIView):
    """GET /api/admin/chat/sessions/{id}/ - Retrieve any session with all messages."""

    permission_classes = [IsAdminRole]

    def get(self, request, session_id):
        session = get_object_or_404(
            ChatSession.objects.select_related("user", "agent").prefetch_related("messages__sender"),
            id=session_id,
        )
        return Response(
            ChatSessionDetailSerializer(session, context={"is_admin": True}).data,
            status=status.HTTP_200_OK,
        )


class AdminSessionAssignView(APIView):
    """POST /api/admin/chat/sessions/{id}/assign/ - Assign session to an admin agent."""

    permission_classes = [IsAdminRole]

    def post(self, request, session_id):
        session = get_object_or_404(ChatSession.objects.select_related("user", "agent"), id=session_id)
        serializer = AssignAgentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        agent_id = serializer.validated_data.get("agent_id")
        if agent_id is not None:
            agent = get_object_or_404(User, id=agent_id, role=User.Role.ADMIN)
        else:
            agent = request.user

        session_data = assign_agent_to_session(session=session, agent=agent)
        return Response(session_data, status=status.HTTP_200_OK)


class AdminSessionResolveView(APIView):
    """POST /api/admin/chat/sessions/{id}/resolve/ - Mark a session as resolved."""

    permission_classes = [IsAdminRole]

    def post(self, request, session_id):
        session = get_object_or_404(ChatSession.objects.select_related("user", "agent"), id=session_id)
        session_data = resolve_session(session=session, resolved_by=request.user)
        return Response(session_data, status=status.HTTP_200_OK)


class AdminSessionSearchView(generics.ListAPIView):
    """
    GET /api/admin/chat/sessions/search/?q=<query>
    Search chat history across session titles, customer email/name, and message contents.
    """

    serializer_class = ChatSessionSerializer
    permission_classes = [IsAdminRole]

    def get_queryset(self):
        query = self.request.query_params.get("q", "").strip()
        queryset = _base_session_queryset()
        if query:
            queryset = queryset.filter(
                Q(title__icontains=query)
                | Q(user__email__icontains=query)
                | Q(user__first_name__icontains=query)
                | Q(user__last_name__icontains=query)
                | Q(messages__content__icontains=query)
            ).distinct()

        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        return queryset


class AdminMessageCreateView(APIView):
    """POST /api/admin/chat/sessions/{id}/messages/ - Send an agent reply to a session."""

    permission_classes = [IsAdminRole]

    def post(self, request, session_id):
        session = get_object_or_404(ChatSession.objects.select_related("user", "agent"), id=session_id)
        serializer = CreateMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = process_incoming_message(
            session=session,
            sender=request.user,
            content=serializer.validated_data["content"],
            message_type=serializer.validated_data["message_type"],
            metadata=serializer.validated_data["metadata"],
        )
        return Response(result, status=status.HTTP_201_CREATED)
