"""Serializers for ChatSession and Message resources."""
from rest_framework import serializers

from accounts.serializers import UserSerializer

from .models import ChatSession, Message

MAX_SESSION_MESSAGES = 200
INTERNAL_METADATA_KEYS = {"provider", "model", "confidence", "trigger", "needs_handoff", "topic"}


class MessageSerializer(serializers.ModelSerializer):
    """Serialized representation of a chat message."""

    sender = UserSerializer(read_only=True)
    sender_type = serializers.SerializerMethodField()
    sender_name = serializers.SerializerMethodField()
    metadata = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = [
            "id",
            "session",
            "sender",
            "sender_type",
            "sender_name",
            "content",
            "message_type",
            "metadata",
            "created_at",
        ]
        read_only_fields = ["id", "session", "sender", "sender_type", "sender_name", "created_at"]

    def get_metadata(self, obj) -> dict:
        meta = dict(obj.metadata or {})
        if not self.context.get("is_admin", False):
            for key in INTERNAL_METADATA_KEYS:
                meta.pop(key, None)
        return meta

    def get_sender_type(self, obj) -> str:
        if obj.metadata and obj.metadata.get("sender_type"):
            return obj.metadata["sender_type"]
        if obj.message_type == Message.MessageType.SYSTEM:
            return "system"
        if obj.sender is None:
            return "ai"
        return "agent" if obj.sender.is_admin_role else "user"

    def get_sender_name(self, obj) -> str:
        sender_type = self.get_sender_type(obj)
        if sender_type == "ai":
            return "VS Code AI Assistant"
        if sender_type == "system":
            return "System"
        if obj.sender:
            return obj.sender.display_name
        return "Unknown"


class CreateMessageSerializer(serializers.Serializer):
    """Validate incoming message payloads."""

    content = serializers.CharField(required=True, allow_blank=False, max_length=5000)
    message_type = serializers.ChoiceField(
        choices=Message.MessageType.choices,
        default=Message.MessageType.TEXT,
        required=False,
    )
    metadata = serializers.JSONField(required=False, default=dict)

    def validate_content(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Message content cannot be empty.")
        return cleaned


class ChatSessionSerializer(serializers.ModelSerializer):
    """Summary serializer for chat session lists."""

    user = UserSerializer(read_only=True)
    agent = UserSerializer(read_only=True)
    last_message = serializers.SerializerMethodField()
    message_count = serializers.SerializerMethodField()

    class Meta:
        model = ChatSession
        fields = [
            "id",
            "user",
            "agent",
            "title",
            "status",
            "is_ai_handled",
            "last_message",
            "message_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_last_message(self, obj):
        last = getattr(obj, "prefetched_last_message", None)
        if last is None:
            last = obj.messages.select_related("sender").order_by("-created_at").first()
        if not last:
            return None
        return {
            "id": str(last.id),
            "content": last.content,
            "message_type": last.message_type,
            "sender_type": MessageSerializer(last).get_sender_type(last),
            "created_at": last.created_at.isoformat(),
        }

    def get_message_count(self, obj) -> int:
        if hasattr(obj, "annotated_message_count"):
            return obj.annotated_message_count
        return obj.messages.count()


class ChatSessionDetailSerializer(ChatSessionSerializer):
    """Detailed serializer including the most recent session messages (capped)."""

    messages = serializers.SerializerMethodField()

    class Meta(ChatSessionSerializer.Meta):
        fields = ChatSessionSerializer.Meta.fields + ["messages"]

    def get_messages(self, obj):
        total = obj.messages.count()
        qs = obj.messages.select_related("sender").order_by("created_at")
        if total > MAX_SESSION_MESSAGES:
            qs = qs[total - MAX_SESSION_MESSAGES :]
        return MessageSerializer(qs, many=True, context=self.context).data


class CreateSessionSerializer(serializers.Serializer):
    """Validate payload for creating a new chat session."""

    title = serializers.CharField(required=False, allow_blank=True, max_length=255)
    initial_message = serializers.CharField(required=False, allow_blank=True, max_length=5000)

    def validate_title(self, value: str) -> str:
        return value.strip() or "New Support Chat"

    def validate_initial_message(self, value: str) -> str:
        return value.strip()


class AssignAgentSerializer(serializers.Serializer):
    """Optional agent_id to assign a session to (defaults to requesting admin)."""

    agent_id = serializers.IntegerField(required=False, allow_null=True)


class HandoffRequestSerializer(serializers.Serializer):
    """Optional reason when requesting a human support agent."""

    reason = serializers.CharField(required=False, allow_blank=True, max_length=500)
