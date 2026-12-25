"""Tests for Chat REST APIs and Django Channels WebSocket consumers."""
from unittest.mock import patch

from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import TransactionTestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from ai_agent.service import AIResponse

from .middleware import JWTAuthMiddlewareStack
from .models import ChatSession, Message
from .routing import websocket_urlpatterns

User = get_user_model()


class ChatRESTAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="user1@example.com", password="StrongPassword!123", first_name="User", last_name="One"
        )
        self.other_user = User.objects.create_user(
            email="user2@example.com", password="StrongPassword!123", first_name="User", last_name="Two"
        )
        self.admin = User.objects.create_user(
            email="agent@example.com",
            password="StrongPassword!123",
            first_name="Agent",
            last_name="Smith",
            role="admin",
        )

    @patch("chat.services.ai_agent_service.generate_reply")
    def test_create_session_and_send_message_with_ai_reply(self, mock_ai):
        mock_ai.return_value = AIResponse(
            content="Create a launch.json file and press F5 to debug Python.",
            confidence=0.92,
            needs_handoff=False,
            provider="gemini",
            metadata={"model": "gemini-3.1-flash-lite"},
        )
        self.client.force_authenticate(user=self.user)
        create_res = self.client.post(
            reverse("chat-session-list-create"),
            {"title": "Debugging Help"},
            format="json",
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        session_id = create_res.data["id"]
        self.assertEqual(create_res.data["session"]["id"], session_id)

        msg_res = self.client.post(
            reverse("chat-message-create", args=[session_id]),
            {"content": "How do I set breakpoints and debug Python using launch.json?"},
            format="json",
        )
        self.assertEqual(msg_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(msg_res.data["message"]["content"], "How do I set breakpoints and debug Python using launch.json?")
        self.assertIsNotNone(msg_res.data["ai_reply"])
        self.assertEqual(msg_res.data["ai_reply"]["sender_type"], "ai")
        self.assertIsNone(msg_res.data["handoff_message"])

        detail_res = self.client.get(reverse("chat-session-detail", args=[session_id]))
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(detail_res.data["messages"]), 2)
        # Customer view must strip internal AI metadata (provider, model, confidence)
        ai_meta = detail_res.data["messages"][1]["metadata"]
        self.assertNotIn("provider", ai_meta)
        self.assertNotIn("model", ai_meta)
        self.assertNotIn("confidence", ai_meta)

        # Admin view retains internal AI metadata
        self.client.force_authenticate(user=self.admin)
        admin_detail = self.client.get(reverse("admin-chat-session-detail", args=[session_id]))
        self.assertEqual(admin_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(admin_detail.data["messages"][1]["metadata"]["provider"], "gemini")

    def test_user_isolation_and_admin_permissions(self):
        session = ChatSession.objects.create(user=self.user, title="Private Session")

        self.client.force_authenticate(user=self.other_user)
        self.assertEqual(
            self.client.get(reverse("chat-session-detail", args=[session.id])).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                reverse("chat-message-create", args=[session.id]),
                {"content": "Intrusion"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(reverse("admin-chat-session-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_handoff_assign_agent_reply_search_and_resolve(self):
        self.client.force_authenticate(user=self.user)
        session = ChatSession.objects.create(user=self.user, title="Remote SSH Issue")

        # User requests human handoff
        handoff_res = self.client.post(
            reverse("chat-handoff", args=[session.id]),
            {"reason": "SSH keeps timing out"},
            format="json",
        )
        self.assertEqual(handoff_res.status_code, status.HTTP_200_OK)
        session.refresh_from_db()
        self.assertFalse(session.is_ai_handled)
        self.assertEqual(session.status, ChatSession.Status.WAITING)

        # Admin filters waiting/unassigned sessions
        self.client.force_authenticate(user=self.admin)
        list_res = self.client.get(
            reverse("admin-chat-session-list"),
            {"status": "waiting", "unassigned": "true"},
        )
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(list_res.data["count"], 1)

        # Admin searches by message text (both /search/?q= and ?search= query param)
        search_res = self.client.get(reverse("admin-chat-session-search"), {"q": "timing out"})
        self.assertEqual(search_res.status_code, status.HTTP_200_OK)
        self.assertEqual(search_res.data["count"], 1)

        filter_search_res = self.client.get(reverse("admin-chat-session-list"), {"search": "timing out"})
        self.assertEqual(filter_search_res.status_code, status.HTTP_200_OK)
        self.assertEqual(filter_search_res.data["count"], 1)

        # Admin assigns self
        assign_res = self.client.post(
            reverse("admin-chat-session-assign", args=[session.id]),
            {},
            format="json",
        )
        self.assertEqual(assign_res.status_code, status.HTTP_200_OK)
        self.assertEqual(assign_res.data["status"], ChatSession.Status.ACTIVE)
        self.assertEqual(assign_res.data["agent"]["id"], self.admin.id)

        # Admin sends reply (no AI reply generated)
        agent_msg_res = self.client.post(
            reverse("admin-chat-message-create", args=[session.id]),
            {"content": "Let's check your ~/.ssh/config file."},
            format="json",
        )
        self.assertEqual(agent_msg_res.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(agent_msg_res.data["ai_reply"])
        self.assertEqual(agent_msg_res.data["message"]["sender_type"], "agent")

        # Admin resolves session
        resolve_res = self.client.post(reverse("admin-chat-session-resolve", args=[session.id]))
        self.assertEqual(resolve_res.status_code, status.HTTP_200_OK)
        self.assertEqual(resolve_res.data["status"], ChatSession.Status.RESOLVED)

    @override_settings(AI_DAILY_MESSAGE_LIMIT=1)
    @patch("chat.services.ai_agent_service.generate_reply")
    def test_daily_ai_quota_enforced_server_side(self, mock_ai):
        mock_ai.return_value = AIResponse(
            content="Reply 1",
            confidence=0.9,
            needs_handoff=False,
            provider="gemini",
        )
        self.client.force_authenticate(user=self.user)
        session = ChatSession.objects.create(user=self.user, title="Quota Test")

        first = self.client.post(
            reverse("chat-message-create", args=[session.id]),
            {"content": "Question 1"},
            format="json",
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertIsNotNone(first.data["ai_reply"])

        second = self.client.post(
            reverse("chat-message-create", args=[session.id]),
            {"content": "Question 2"},
            format="json",
        )
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(second.data["ai_reply"])
        self.assertIn("limit", second.data["system_message"]["content"].lower())
        self.assertEqual(mock_ai.call_count, 1)

    def test_auto_handoff_when_user_asks_for_human(self):
        self.client.force_authenticate(user=self.user)
        session = ChatSession.objects.create(user=self.user, title="Human Please")
        res = self.client.post(
            reverse("chat-message-create", args=[session.id]),
            {"content": "I want to talk to a human agent"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertIsNotNone(res.data["handoff_message"])
        session.refresh_from_db()
        self.assertEqual(session.status, ChatSession.Status.WAITING)
        self.assertFalse(session.is_ai_handled)


class ChatWebSocketTests(TransactionTestCase):
    def setUp(self):
        self.app = JWTAuthMiddlewareStack(URLRouter(websocket_urlpatterns))
        self.user = User.objects.create_user(email="wsuser@example.com", password="StrongPassword!123")
        self.other = User.objects.create_user(email="wsother@example.com", password="StrongPassword!123")
        self.admin = User.objects.create_user(
            email="wsadmin@example.com", password="StrongPassword!123", role="admin"
        )
        self.session = ChatSession.objects.create(user=self.user, title="WS Test")
        self.user_token = str(RefreshToken.for_user(self.user).access_token)
        self.other_token = str(RefreshToken.for_user(self.other).access_token)
        self.admin_token = str(RefreshToken.for_user(self.admin).access_token)

    async def test_unauthenticated_and_unauthorized_connections_rejected(self):
        comm_no_auth = WebsocketCommunicator(self.app, f"/ws/chat/{self.session.id}/")
        connected, close_code = await comm_no_auth.connect()
        self.assertFalse(connected)
        self.assertEqual(close_code, 4001)

        comm_other = WebsocketCommunicator(
            self.app, f"/ws/chat/{self.session.id}/?token={self.other_token}"
        )
        connected, close_code = await comm_other.connect()
        self.assertFalse(connected)
        self.assertEqual(close_code, 4003)

    @patch("chat.consumers.ai_agent_service.stream_reply")
    async def test_chat_events_end_to_end(self, mock_stream):
        def fake_stream(user_message, conversation_history=None):
            yield "Open Extensions ", None
            yield "with Ctrl+Shift+X.", None
            yield "", AIResponse(
                content="Open Extensions with Ctrl+Shift+X.",
                confidence=0.95,
                needs_handoff=False,
                provider="gemini",
                metadata={"model": "gemini-3.1-flash-lite", "streamed": True},
            )

        mock_stream.side_effect = fake_stream
        user_comm = WebsocketCommunicator(
            self.app, f"/ws/chat/{self.session.id}/?token={self.user_token}"
        )
        admin_comm = WebsocketCommunicator(
            self.app, f"/ws/admin/notifications/?token={self.admin_token}"
        )

        connected_u, _ = await user_comm.connect()
        self.assertTrue(connected_u)
        joined = await user_comm.receive_json_from()
        self.assertEqual(joined["event"], "user_joined")

        connected_a, _ = await admin_comm.connect()
        self.assertTrue(connected_a)

        # Typing start/stop
        await user_comm.send_json_to({"event": "typing_start"})
        typing_on = await user_comm.receive_json_from()
        self.assertEqual(typing_on["event"], "user_typing")
        self.assertTrue(typing_on["data"]["is_typing"])

        await user_comm.send_json_to({"event": "typing_stop"})
        typing_off = await user_comm.receive_json_from()
        self.assertEqual(typing_off["event"], "user_typing")
        self.assertFalse(typing_off["data"]["is_typing"])

        # Send message using frontend {type, payload} envelope -> instant user message + streamed AI reply
        await user_comm.send_json_to(
            {"type": "send_message", "payload": {"content": "How do I manage VS Code extensions?"}}
        )
        msg_user = await user_comm.receive_json_from(timeout=5)
        stream_start = await user_comm.receive_json_from(timeout=5)
        stream_chunk_1 = await user_comm.receive_json_from(timeout=5)
        stream_chunk_2 = await user_comm.receive_json_from(timeout=5)
        stream_end = await user_comm.receive_json_from(timeout=5)

        self.assertEqual(msg_user["event"], "new_message")
        self.assertEqual(msg_user["type"], "new_message")
        self.assertEqual(msg_user["data"]["message"]["sender_type"], "user")
        self.assertEqual(msg_user["payload"]["sender_type"], "user")
        self.assertEqual(stream_start["event"], "ai_stream_start")
        self.assertEqual(stream_chunk_1["event"], "ai_stream_chunk")
        self.assertEqual(stream_chunk_1["data"]["chunk"], "Open Extensions ")
        self.assertEqual(stream_chunk_2["event"], "ai_stream_chunk")
        self.assertEqual(stream_chunk_2["data"]["chunk"], "with Ctrl+Shift+X.")
        self.assertEqual(stream_end["event"], "ai_stream_end")
        self.assertEqual(stream_end["data"]["message"]["sender_type"], "ai")
        self.assertEqual(stream_end["data"]["message"]["content"], "Open Extensions with Ctrl+Shift+X.")

        # Request handoff -> session event + admin notification
        await user_comm.send_json_to(
            {"event": "request_handoff", "data": {"reason": "Need live help"}}
        )
        handoff_msg = await user_comm.receive_json_from(timeout=5)
        status_evt = await user_comm.receive_json_from(timeout=5)
        admin_evt = await admin_comm.receive_json_from(timeout=5)

        self.assertEqual(handoff_msg["event"], "new_message")
        self.assertEqual(handoff_msg["data"]["message"]["message_type"], Message.MessageType.HANDOFF_REQUEST)
        self.assertEqual(status_evt["event"], "session_status_changed")
        self.assertEqual(status_evt["data"]["status"], ChatSession.Status.WAITING)
        self.assertEqual(status_evt["payload"], ChatSession.Status.WAITING)
        self.assertEqual(admin_evt["event"], "session_status_changed")

        await user_comm.disconnect()
        await admin_comm.disconnect()
