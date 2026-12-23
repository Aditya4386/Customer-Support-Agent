"""Tests for the VS Code AI support agent (official Google Gemini API + KB fallback)."""
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from ai_agent.knowledge_base import search_knowledge_base
from ai_agent.service import (
    AIAgentService,
    SupportReplySchema,
    _build_gemini_contents,
    detect_handoff_request,
)


class AIAgentTests(SimpleTestCase):
    def test_knowledge_base_matches_vscode_topics(self):
        matches = search_knowledge_base("How do I configure launch.json breakpoints to debug Python?")
        self.assertTrue(len(matches) > 0)
        topics = [article.topic for article, _ in matches]
        self.assertIn("debugging", topics)

    def test_explicit_handoff_detection(self):
        wants, reason = detect_handoff_request("Can I talk to a human agent please?")
        self.assertTrue(wants)
        self.assertEqual(reason, "user_requested_human")

        wants, reason = detect_handoff_request("How do I open settings.json in VS Code?")
        self.assertFalse(wants)
        self.assertIsNone(reason)

    def test_fallback_kb_returns_confident_answer(self):
        service = AIAgentService()
        service.api_key = ""
        res = service.generate_reply("How do I install VS Code extensions and disable conflicts?")
        self.assertFalse(res.needs_handoff)
        self.assertEqual(res.provider, "fallback_kb")
        self.assertIn("Extensions", res.content)

    def test_fallback_kb_triggers_handoff_for_unknown_query(self):
        service = AIAgentService()
        service.api_key = ""
        res = service.generate_reply("What is the refund policy for my annual invoice #9941?")
        self.assertTrue(res.needs_handoff)
        self.assertEqual(res.handoff_reason, "low_ai_confidence")

    def test_explicit_human_request_in_service(self):
        service = AIAgentService()
        service.api_key = ""
        res = service.generate_reply("Please connect me with a real person")
        self.assertTrue(res.needs_handoff)
        self.assertEqual(res.handoff_reason, "user_requested_human")

    def test_gemini_contents_alternates_user_and_model_roles(self):
        history = [
            {"role": "assistant", "content": "Welcome!"},  # leading model turn stripped
            {"role": "user", "content": "Hi"},
            {"role": "user", "content": "I have a Python issue"},  # consecutive merged
            {"role": "assistant", "content": "Which version of Python?"},
        ]
        contents = _build_gemini_contents(history, "Python 3.12 with venv")
        roles = [c.role for c in contents]
        self.assertEqual(roles, ["user", "model", "user"])
        self.assertIn("I have a Python issue", contents[0].parts[0].text)
        self.assertEqual(contents[-1].parts[0].text, "Python 3.12 with venv")

    @patch("google.genai.Client")
    def test_gemini_provider_structured_output_and_handoff(self, mock_client_cls):
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client

        # Normal high-confidence answer via response.parsed
        mock_client.models.generate_content.return_value = SimpleNamespace(
            parsed=SupportReplySchema(
                reply="Press `Ctrl+Shift+P` and search for Open User Settings (JSON).",
                confidence=0.92,
                needs_handoff=False,
                handoff_reason=None,
            ),
            text="",
        )

        service = AIAgentService()
        service.api_key = "test-gemini-key"
        service.model = "gemini-3.1-flash-lite"

        res = service.generate_reply(
            "How do I open settings.json?",
            conversation_history=[{"role": "user", "content": "How do I open settings.json?"}],
        )
        self.assertEqual(res.provider, "gemini")
        self.assertEqual(res.metadata["model"], "gemini-3.1-flash-lite")
        self.assertFalse(res.needs_handoff)
        self.assertAlmostEqual(res.confidence, 0.92)
        self.assertIn("Ctrl+Shift+P", res.content)

        # Verify official SDK call shape
        self.assertEqual(mock_client_cls.call_args.kwargs["api_key"], "test-gemini-key")
        self.assertIn("http_options", mock_client_cls.call_args.kwargs)
        call_kwargs = mock_client.models.generate_content.call_args.kwargs
        self.assertEqual(call_kwargs["model"], "gemini-3.1-flash-lite")
        self.assertEqual(call_kwargs["config"].response_mime_type, "application/json")
        self.assertIs(call_kwargs["config"].response_schema, SupportReplySchema)
        self.assertTrue(bool(call_kwargs["config"].system_instruction))

        # Handoff triggered by structured output
        mock_client.models.generate_content.return_value = SimpleNamespace(
            parsed=SupportReplySchema(
                reply="I'll connect you with a human support agent for your billing issue.",
                confidence=0.25,
                needs_handoff=True,
                handoff_reason="billing_issue",
            ),
            text="",
        )
        res2 = service.generate_reply("I was double-charged on my invoice")
        self.assertTrue(res2.needs_handoff)
        self.assertEqual(res2.handoff_reason, "billing_issue")

    @patch("google.genai.Client")
    def test_gemini_error_falls_back_to_local_kb(self, mock_client_cls):
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        mock_client.models.generate_content.side_effect = RuntimeError("API unavailable")

        service = AIAgentService()
        service.api_key = "test-gemini-key"
        res = service.generate_reply("How do I install VS Code extensions?")
        self.assertEqual(res.provider, "fallback_kb")
        self.assertFalse(res.needs_handoff)

    @patch("google.genai.Client")
    def test_gemini_stream_strips_split_handoff_marker(self, mock_client_cls):
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        mock_client.models.generate_content_stream.return_value = [
            SimpleNamespace(text="I will connect you to a human agent. [NEEDS_"),
            SimpleNamespace(text="HANDOFF]"),
        ]

        service = AIAgentService()
        service.api_key = "test-gemini-key"
        chunks = []
        final = None
        for delta, response in service.stream_reply("My corporate invoice failed"):
            if delta:
                chunks.append(delta)
            if response is not None:
                final = response

        combined = "".join(chunks)
        self.assertNotIn("[NEEDS_HANDOFF]", combined)
        self.assertIsNotNone(final)
        self.assertTrue(final.needs_handoff)
        self.assertEqual(final.provider, "gemini")
        self.assertTrue(final.metadata.get("streamed"))
        self.assertNotIn("[NEEDS_HANDOFF]", final.content)
