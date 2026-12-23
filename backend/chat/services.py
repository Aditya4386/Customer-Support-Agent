"""Shared chat business logic and WebSocket broadcast helpers."""
import json
import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.utils import timezone

from ai_agent.service import ai_agent_service

from .models import ChatSession, Message
from .serializers import ChatSessionSerializer, MessageSerializer

logger = logging.getLogger(__name__)

ADMIN_NOTIFICATION_GROUP = "admin_notifications"


def session_group_name(session_id) -> str:
    return f"chat_{session_id}"


def broadcast_to_group(group_name: str, event_type: str, payload: dict) -> None:
    """Broadcast a structured event to a Channels group synchronously."""
    channel_layer = get_channel_layer()
    if not channel_layer:
        return
    try:
        safe_payload = json.loads(json.dumps(payload, default=str))
        async_to_sync(channel_layer.group_send)(
            group_name,
            {
                "type": "chat.event",
                "event": event_type,
                "data": safe_payload,
            },
        )
    except Exception as exc:
        logger.warning("Failed to broadcast '%s' to group '%s': %s", event_type, group_name, exc)


def broadcast_to_session(session_id, event_type: str, payload: dict) -> None:
    broadcast_to_group(session_group_name(session_id), event_type, payload)


def broadcast_to_admins(event_type: str, payload: dict) -> None:
    broadcast_to_group(ADMIN_NOTIFICATION_GROUP, event_type, payload)


def build_ai_conversation_history(session: ChatSession) -> list[dict]:
    """Convert recent session messages into chat history format for the AI agent."""
    history: list[dict] = []
    messages = session.messages.select_related("sender").order_by("created_at")
    for msg in messages:
        if msg.message_type != Message.MessageType.TEXT:
            continue
        sender_type = msg.metadata.get("sender_type") if msg.metadata else None
        if sender_type == "ai" or msg.sender is None:
            history.append({"role": "assistant", "content": msg.content})
        elif sender_type == "user" or (msg.sender and not msg.sender.is_admin_role):
            history.append({"role": "user", "content": msg.content})
        else:
            history.append({"role": "assistant", "content": msg.content})
    return history


def create_message_and_broadcast(
    session: ChatSession,
    content: str,
    sender=None,
    message_type: str = Message.MessageType.TEXT,
    metadata: dict | None = None,
) -> tuple[Message, dict]:
    """Persist a message, touch session.updated_at, and broadcast 'new_message'."""
    meta = dict(metadata or {})
    if "sender_type" not in meta:
        if message_type == Message.MessageType.SYSTEM:
            meta["sender_type"] = "system"
        elif sender is None:
            meta["sender_type"] = "ai"
        else:
            meta["sender_type"] = "agent" if sender.is_admin_role else "user"

    message = Message.objects.create(
        session=session,
        sender=sender,
        content=content,
        message_type=message_type,
        metadata=meta,
    )
    session.updated_at = timezone.now()
    session.save(update_fields=["updated_at"])

    serialized = MessageSerializer(message).data
    broadcast_to_session(session.id, "new_message", {"message": serialized, "session_id": str(session.id)})
    return message, serialized


def trigger_handoff(
    session: ChatSession,
    requested_by=None,
    reason: str = "user_requested_human",
) -> tuple[Message, dict]:
    """Transition a session from AI handling to waiting for a human support agent."""
    handoff_note = reason.strip() if reason else "user_requested_human"
    content = (
        "Human agent requested. An available support agent will join this conversation shortly."
    )
    if handoff_note not in {"user_requested_human", "low_ai_confidence"}:
        content = f"Human agent requested: {handoff_note}"

    session.is_ai_handled = False
    if session.status != ChatSession.Status.WAITING and session.agent is None:
        session.status = ChatSession.Status.WAITING
    session.save(update_fields=["is_ai_handled", "status", "updated_at"])

    handoff_msg, handoff_data = create_message_and_broadcast(
        session=session,
        sender=requested_by,
        content=content,
        message_type=Message.MessageType.HANDOFF_REQUEST,
        metadata={
            "sender_type": "system" if requested_by is None else ("agent" if requested_by.is_admin_role else "user"),
            "reason": handoff_note,
        },
    )

    status_payload = {
        "session_id": str(session.id),
        "status": session.status,
        "is_ai_handled": session.is_ai_handled,
        "reason": handoff_note,
        "session": ChatSessionSerializer(session).data,
    }
    broadcast_to_session(session.id, "session_status_changed", status_payload)
    broadcast_to_admins("session_status_changed", status_payload)
    return handoff_msg, handoff_data


def assign_agent_to_session(session: ChatSession, agent) -> dict:
    """Assign a human admin agent to a chat session and broadcast updates."""
    session.agent = agent
    session.is_ai_handled = False
    session.status = ChatSession.Status.ACTIVE
    session.save(update_fields=["agent", "is_ai_handled", "status", "updated_at"])

    create_message_and_broadcast(
        session=session,
        sender=None,
        content=f"{agent.display_name} has joined the chat.",
        message_type=Message.MessageType.SYSTEM,
        metadata={"sender_type": "system", "event": "agent_assigned", "agent_id": agent.id},
    )

    session_data = ChatSessionSerializer(session).data
    agent_payload = {
        "session_id": str(session.id),
        "agent": session_data["agent"],
        "status": session.status,
        "is_ai_handled": session.is_ai_handled,
        "session": session_data,
    }
    broadcast_to_session(session.id, "agent_assigned", agent_payload)
    broadcast_to_session(session.id, "session_status_changed", agent_payload)
    broadcast_to_admins("agent_assigned", agent_payload)
    return session_data


def resolve_session(session: ChatSession, resolved_by) -> dict:
    """Mark a chat session as resolved and notify all participants."""
    session.status = ChatSession.Status.RESOLVED
    session.save(update_fields=["status", "updated_at"])

    create_message_and_broadcast(
        session=session,
        sender=None,
        content=f"This conversation was marked as resolved by {resolved_by.display_name}.",
        message_type=Message.MessageType.SYSTEM,
        metadata={"sender_type": "system", "event": "resolved", "resolved_by": resolved_by.id},
    )

    session_data = ChatSessionSerializer(session).data
    status_payload = {
        "session_id": str(session.id),
        "status": session.status,
        "is_ai_handled": session.is_ai_handled,
        "session": session_data,
    }
    broadcast_to_session(session.id, "session_status_changed", status_payload)
    broadcast_to_admins("session_status_changed", status_payload)
    return session_data


def save_user_message_for_stream(
    session: ChatSession,
    sender,
    content: str,
    message_type: str = Message.MessageType.TEXT,
    metadata: dict | None = None,
) -> tuple[dict, bool, list[dict]]:
    """
    Persist and broadcast the incoming user/agent message immediately, returning
    `(user_msg_data, should_stream_ai, conversation_history)` so the consumer can
    stream the AI reply separately without delaying the user's message.
    """
    if (
        session.title == "New Support Chat"
        and not sender.is_admin_role
        and not session.messages.exists()
    ):
        session.title = content[:60] + ("..." if len(content) > 60 else "")
        session.save(update_fields=["title", "updated_at"])

    _, user_msg_data = create_message_and_broadcast(
        session=session,
        sender=sender,
        content=content,
        message_type=message_type,
        metadata=metadata,
    )

    should_stream_ai = (
        session.is_ai_handled
        and not sender.is_admin_role
        and message_type == Message.MessageType.TEXT
        and session.status in {ChatSession.Status.ACTIVE, ChatSession.Status.WAITING}
    )
    history = build_ai_conversation_history(session) if should_stream_ai else []
    return user_msg_data, should_stream_ai, history


def process_incoming_message(
    session: ChatSession,
    sender,
    content: str,
    message_type: str = Message.MessageType.TEXT,
    metadata: dict | None = None,
) -> dict:
    """
    Save an incoming message, broadcast it, and (if AI-handled customer message)
    generate and broadcast an AI reply and/or trigger human handoff.
    """
    # Auto-title new sessions from the first customer message if still default.
    if (
        session.title == "New Support Chat"
        and not sender.is_admin_role
        and not session.messages.exists()
    ):
        session.title = content[:60] + ("..." if len(content) > 60 else "")
        session.save(update_fields=["title", "updated_at"])

    user_msg, user_msg_data = create_message_and_broadcast(
        session=session,
        sender=sender,
        content=content,
        message_type=message_type,
        metadata=metadata,
    )

    ai_msg_data = None
    handoff_msg_data = None

    # Only generate AI response when customer sends a normal text message and AI is active.
    if (
        session.is_ai_handled
        and not sender.is_admin_role
        and message_type == Message.MessageType.TEXT
        and session.status in {ChatSession.Status.ACTIVE, ChatSession.Status.WAITING}
    ):
        history = build_ai_conversation_history(session)
        ai_result = ai_agent_service.generate_reply(
            user_message=content,
            conversation_history=history,
        )
        _, ai_msg_data = create_message_and_broadcast(
            session=session,
            sender=None,
            content=ai_result.content,
            message_type=Message.MessageType.TEXT,
            metadata={
                "sender_type": "ai",
                "is_ai": True,
                "confidence": ai_result.confidence,
                "provider": ai_result.provider,
                "needs_handoff": ai_result.needs_handoff,
                **ai_result.metadata,
            },
        )
        if ai_result.needs_handoff:
            _, handoff_msg_data = trigger_handoff(
                session=session,
                requested_by=sender,
                reason=ai_result.handoff_reason or "low_ai_confidence",
            )

    return {
        "message": user_msg_data,
        "ai_reply": ai_msg_data,
        "handoff_message": handoff_msg_data,
        "session": ChatSessionSerializer(session).data,
    }
