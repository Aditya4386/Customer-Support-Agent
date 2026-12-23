"""Django Channels WebSocket consumers for real-time chat and admin alerts."""
import asyncio
import json
import logging
import uuid
from datetime import datetime, timezone

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.contrib.auth import get_user_model

from ai_agent.service import ai_agent_service

from .models import ChatSession, Message
from .services import (
    ADMIN_NOTIFICATION_GROUP,
    save_user_message_for_stream,
    session_group_name,
    trigger_handoff,
)

logger = logging.getLogger(__name__)
User = get_user_model()


class ChatConsumer(AsyncWebsocketConsumer):
    """
    Real-time WebSocket consumer for a single chat session.
    URL: ws/chat/<session_id>/?token=<jwt>

    Client -> Server events:
      - join_session
      - send_message
      - typing_start
      - typing_stop
      - request_handoff

    Server -> Client events:
      - new_message
      - user_typing
      - user_joined
      - user_left
      - session_status_changed
      - agent_assigned
      - error
    """

    async def connect(self):
        self.user = self.scope.get("user")
        self.session_id = str(self.scope["url_route"]["kwargs"]["session_id"])
        self.room_group_name = session_group_name(self.session_id)
        self.joined = False

        if not self.user or not self.user.is_authenticated:
            await self.close(code=4001)
            return

        if not await self._can_access_session(self.session_id, self.user):
            await self.close(code=4003)
            return

        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        await self.accept()
        self.joined = True

        await self.channel_layer.group_send(
            self.room_group_name,
            {
                "type": "chat.event",
                "event": "user_joined",
                "data": {
                    "session_id": self.session_id,
                    "user": self._user_summary(self.user),
                },
            },
        )

    async def disconnect(self, close_code):
        if getattr(self, "joined", False):
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    "type": "chat.event",
                    "event": "user_left",
                    "data": {
                        "session_id": self.session_id,
                        "user": self._user_summary(self.user),
                    },
                },
            )
            await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        if not text_data:
            return

        try:
            payload = json.loads(text_data)
        except json.JSONDecodeError:
            await self._send_error("Invalid JSON payload.")
            return

        event = payload.get("event") or payload.get("type")
        if isinstance(payload.get("data"), dict):
            data = payload["data"]
        elif isinstance(payload.get("payload"), dict):
            data = payload["payload"]
        else:
            data = payload

        if event == "join_session":
            await self._handle_join_session(data)
        elif event == "send_message":
            await self._handle_send_message(data)
        elif event == "typing_start":
            await self._handle_typing(is_typing=True)
        elif event == "typing_stop":
            await self._handle_typing(is_typing=False)
        elif event == "request_handoff":
            await self._handle_request_handoff(data)
        else:
            await self._send_error(f"Unsupported event: {event}")

    async def _handle_join_session(self, data: dict):
        requested_session = str(data.get("session_id") or self.session_id)
        if requested_session != self.session_id:
            if not await self._can_access_session(requested_session, self.user):
                await self._send_error("You do not have permission to join that session.")
                return
            await self.channel_layer.group_discard(self.room_group_name, self.channel_name)
            self.session_id = requested_session
            self.room_group_name = session_group_name(self.session_id)
            await self.channel_layer.group_add(self.room_group_name, self.channel_name)

        await self.channel_layer.group_send(
            self.room_group_name,
            {
                "type": "chat.event",
                "event": "user_joined",
                "data": {
                    "session_id": self.session_id,
                    "user": self._user_summary(self.user),
                },
            },
        )

    async def _handle_send_message(self, data: dict):
        content = str(data.get("content", "")).strip()
        if not content:
            await self._send_error("Message content cannot be empty.")
            return
        if len(content) > 5000:
            await self._send_error("Message content exceeds maximum length of 5000 characters.")
            return

        message_type = data.get("message_type", Message.MessageType.TEXT)
        if message_type not in dict(Message.MessageType.choices):
            message_type = Message.MessageType.TEXT

        metadata = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}

        # 1. Persist and immediately broadcast the user's message before generating AI reply.
        saved = await self._save_message(
            session_id=self.session_id,
            user=self.user,
            content=content,
            message_type=message_type,
            metadata=metadata,
        )
        if saved is None:
            await self._send_error("Chat session not found or access denied.")
            return

        _, should_stream_ai, history = saved
        if should_stream_ai:
            # 2. Stream AI chunks asynchronously so the WebSocket stays responsive.
            asyncio.create_task(
                self._stream_ai_reply(
                    session_id=self.session_id,
                    requested_by=self.user,
                    user_message=content,
                    history=history,
                )
            )

    async def _stream_ai_reply(self, session_id: str, requested_by, user_message: str, history: list[dict]):
        temp_message_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        room = session_group_name(session_id)

        await self.channel_layer.group_send(
            room,
            {
                "type": "chat.event",
                "event": "ai_stream_start",
                "data": {
                    "message_id": temp_message_id,
                    "session_id": session_id,
                    "sender_type": "ai",
                    "sender_name": "VS Code AI Assistant",
                    "created_at": created_at,
                },
            },
        )

        loop = asyncio.get_running_loop()
        queue: asyncio.Queue = asyncio.Queue()

        def _produce():
            try:
                for delta, final_response in ai_agent_service.stream_reply(
                    user_message=user_message,
                    conversation_history=history,
                ):
                    loop.call_soon_threadsafe(queue.put_nowait, (delta, final_response))
            except Exception as exc:
                logger.exception("Error while streaming AI reply: %s", exc)
            finally:
                loop.call_soon_threadsafe(queue.put_nowait, None)

        producer_task = loop.run_in_executor(None, _produce)
        final_ai = None

        while True:
            item = await queue.get()
            if item is None:
                break
            delta, final_response = item
            if delta:
                await self.channel_layer.group_send(
                    room,
                    {
                        "type": "chat.event",
                        "event": "ai_stream_chunk",
                        "data": {
                            "message_id": temp_message_id,
                            "session_id": session_id,
                            "chunk": delta,
                        },
                    },
                )
            if final_response is not None:
                final_ai = final_response

        await producer_task

        if final_ai is not None:
            saved_ai = await self._persist_ai_message(
                session_id=session_id,
                requested_by=requested_by,
                ai_result=final_ai,
            )
            if saved_ai:
                await self.channel_layer.group_send(
                    room,
                    {
                        "type": "chat.event",
                        "event": "ai_stream_end",
                        "data": {
                            "message_id": temp_message_id,
                            "session_id": session_id,
                            "message": saved_ai,
                        },
                    },
                )

    async def _handle_typing(self, is_typing: bool):
        user_summary = self._user_summary(self.user)
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                "type": "chat.event",
                "event": "user_typing",
                "data": {
                    "session_id": self.session_id,
                    "user": user_summary,
                    "user_id": str(user_summary["id"]),
                    "user_name": user_summary["name"],
                    "is_typing": is_typing,
                },
            },
        )

    async def _handle_request_handoff(self, data: dict):
        reason = str(data.get("reason") or "user_requested_human").strip()[:500]
        ok = await self._request_handoff(self.session_id, self.user, reason)
        if not ok:
            await self._send_error("Unable to request handoff for this session.")

    async def chat_event(self, event: dict):
        """Relay a group broadcast event to the connected WebSocket client."""
        event_name = event["event"]
        data = event["data"]
        if event_name == "new_message" and isinstance(data, dict) and "message" in data:
            compat_payload = data["message"]
        elif event_name == "session_status_changed" and isinstance(data, dict) and "status" in data:
            compat_payload = data["status"]
        else:
            compat_payload = data

        await self.send(
            text_data=json.dumps(
                {
                    "event": event_name,
                    "type": event_name,
                    "data": data,
                    "payload": compat_payload,
                },
                default=str,
            )
        )

    async def _send_error(self, message: str):
        await self.send(
            text_data=json.dumps(
                {
                    "event": "error",
                    "type": "error",
                    "data": {"message": message},
                    "payload": {"message": message},
                }
            )
        )

    @staticmethod
    def _user_summary(user) -> dict:
        return {
            "id": user.id,
            "email": user.email,
            "name": user.display_name,
            "role": user.role,
        }

    @database_sync_to_async
    def _can_access_session(self, session_id: str, user) -> bool:
        try:
            session_uuid = uuid.UUID(str(session_id))
        except ValueError:
            return False
        try:
            session = ChatSession.objects.select_related("user").get(id=session_uuid)
        except ChatSession.DoesNotExist:
            return False
        return user.is_admin_role or session.user_id == user.id

    @database_sync_to_async
    def _save_message(self, session_id: str, user, content: str, message_type: str, metadata: dict):
        try:
            session = ChatSession.objects.select_related("user", "agent").get(id=session_id)
        except ChatSession.DoesNotExist:
            return None
        if not (user.is_admin_role or session.user_id == user.id):
            return None
        return save_user_message_for_stream(
            session=session,
            sender=user,
            content=content,
            message_type=message_type,
            metadata=metadata,
        )

    @database_sync_to_async
    def _persist_ai_message(self, session_id: str, requested_by, ai_result):
        from .serializers import MessageSerializer

        try:
            session = ChatSession.objects.select_related("user", "agent").get(id=session_id)
        except ChatSession.DoesNotExist:
            return None

        message = Message.objects.create(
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
        from django.utils import timezone as dj_timezone

        session.updated_at = dj_timezone.now()
        session.save(update_fields=["updated_at"])

        serialized = json.loads(json.dumps(MessageSerializer(message).data, default=str))

        if ai_result.needs_handoff:
            trigger_handoff(
                session=session,
                requested_by=requested_by,
                reason=ai_result.handoff_reason or "low_ai_confidence",
            )

        return serialized

    @database_sync_to_async
    def _request_handoff(self, session_id: str, user, reason: str) -> bool:
        try:
            session = ChatSession.objects.select_related("user", "agent").get(id=session_id)
        except ChatSession.DoesNotExist:
            return False
        if not (user.is_admin_role or session.user_id == user.id):
            return False
        trigger_handoff(session=session, requested_by=user, reason=reason)
        return True


class AdminNotificationConsumer(AsyncWebsocketConsumer):
    """
    Real-time notification stream for online admin support agents.
    URL: ws/admin/notifications/?token=<jwt>
    """

    async def connect(self):
        self.user = self.scope.get("user")
        if not self.user or not self.user.is_authenticated or not self.user.is_admin_role:
            await self.close(code=4003)
            return

        await self.channel_layer.group_add(ADMIN_NOTIFICATION_GROUP, self.channel_name)
        await self._set_online_status(self.user.id, True)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "user") and self.user and self.user.is_authenticated and self.user.is_admin_role:
            await self.channel_layer.group_discard(ADMIN_NOTIFICATION_GROUP, self.channel_name)
            await self._set_online_status(self.user.id, False)

    async def chat_event(self, event: dict):
        event_name = event["event"]
        data = event["data"]
        await self.send(
            text_data=json.dumps(
                {
                    "event": event_name,
                    "type": event_name,
                    "data": data,
                    "payload": data,
                },
                default=str,
            )
        )

    @database_sync_to_async
    def _set_online_status(self, user_id: int, is_online: bool):
        User.objects.filter(id=user_id).update(is_online=is_online)
