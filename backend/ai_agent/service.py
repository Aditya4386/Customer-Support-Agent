"""AI support agent service powered by the official Google Gemini API (google-genai SDK)."""
import json
import logging
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Optional

from django.conf import settings
from pydantic import BaseModel, Field

from .knowledge_base import build_kb_context, search_knowledge_base

logger = logging.getLogger(__name__)

HANDOFF_PATTERNS = (
    r"\b(human|real person|live agent|support agent|human agent|representative|operator)\b",
    r"\b(talk|speak|connect|transfer|escalate)\s+(to|me\s+to|with)\s+(a\s+|an\s+)?(human|person|agent|someone|support|admin|team)\b",
    r"\brequest\s+(a\s+)?handoff\b",
    r"\bneed\s+(a\s+)?human\b",
)

SYSTEM_PROMPT = """You are a knowledgeable, friendly, and concise VS Code Customer Support AI Agent.

Your responsibilities:
- Help users troubleshoot and master Visual Studio Code (installation, extensions, debugging, launch.json, settings.json, shortcuts, terminal, Git, Python/JS/TS, Remote-SSH/WSL/Dev Containers, performance, Copilot, Settings Sync).
- Give clear, numbered, actionable steps using exact VS Code menu names, shortcuts, or setting keys.
- Ground answers in the provided VS Code knowledge base notes when relevant and adapt to the conversation history.
- Set `needs_handoff` to true (and provide a short `handoff_reason`) if the question is unrelated to VS Code, involves billing/account issues, proprietary internal bugs, or if your `confidence` is below the threshold.
- Keep `reply` concise, accurate, and well-structured."""

STREAM_SYSTEM_PROMPT = """You are a knowledgeable, friendly, and concise VS Code Customer Support AI Agent.

Your responsibilities:
- Help users troubleshoot and master Visual Studio Code (installation, extensions, debugging, launch.json, settings.json, shortcuts, terminal, Git, Python/JS/TS, Remote-SSH/WSL/Dev Containers, performance, Copilot, Settings Sync).
- Give clear, numbered, actionable steps using exact VS Code menu names, shortcuts, or setting keys.
- Ground answers in the provided VS Code knowledge base notes when relevant and adapt to the conversation history.
- Respond directly in clean plain text / markdown (do NOT wrap your reply in JSON).
- If the question is unrelated to VS Code, involves billing/account issues, proprietary internal bugs, or you are not confident you can solve it accurately, briefly let the user know you will connect them to a human support agent and append the exact token [NEEDS_HANDOFF] at the very end."""

LOW_CONFIDENCE_MARKER = "[NEEDS_HANDOFF]"

GREETING_PATTERNS = re.compile(
    r"^\s*(hi|hello|hey|good\s+(morning|afternoon|evening)|howdy|greetings)[!.,\s]*$",
    re.IGNORECASE,
)

THANKS_PATTERNS = re.compile(
    r"^\s*(thanks|thank you|thx|cheers|appreciate it|got it|awesome|great)[!.,\s]*$",
    re.IGNORECASE,
)


class SupportReplySchema(BaseModel):
    """Structured output schema passed to Gemini GenerateContentConfig.response_schema."""

    reply: str = Field(
        description="Clear, concise, actionable response to the user's VS Code support question."
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Estimated confidence (0.0 to 1.0) that the reply fully resolves the user's question.",
    )
    needs_handoff: bool = Field(
        description="True when a human support agent should take over (off-topic, billing/account, or low confidence)."
    )
    handoff_reason: Optional[str] = Field(
        default=None,
        description="Short snake_case or plain reason when needs_handoff is true, otherwise null.",
    )


@dataclass
class AIResponse:
    content: str
    confidence: float
    needs_handoff: bool = False
    handoff_reason: str | None = None
    provider: str = "fallback_kb"
    metadata: dict = field(default_factory=dict)


def detect_handoff_request(user_message: str) -> tuple[bool, str | None]:
    """Check whether the user explicitly asks to speak with a human support agent."""
    text = user_message.strip().lower()
    for pattern in HANDOFF_PATTERNS:
        if re.search(pattern, text):
            return True, "user_requested_human"
    return False, None


def _build_gemini_contents(history: list[dict], current_user_message: str):
    """
    Build strictly alternating user/model `types.Content` turns per official Gemini docs.
    Merges consecutive same-role messages and guarantees the conversation starts and ends with 'user'.
    """
    from google.genai import types

    turns: list[tuple[str, str]] = []
    for item in history:
        raw_role = item.get("role")
        content = str(item.get("content", "")).strip()
        if not content:
            continue
        if raw_role == "user":
            role = "user"
        elif raw_role in {"assistant", "model"}:
            role = "model"
        else:
            continue

        if turns and turns[-1][0] == role:
            turns[-1] = (role, f"{turns[-1][1]}\n\n{content}")
        else:
            turns.append((role, content))

    # Gemini multi-turn contents must begin with a user turn.
    while turns and turns[0][0] != "user":
        turns.pop(0)

    # Ensure the latest user message is present as the final user turn.
    current_clean = current_user_message.strip()
    if not turns:
        turns.append(("user", current_clean))
    elif turns[-1][0] == "model":
        turns.append(("user", current_clean))
    elif current_clean not in turns[-1][1]:
        turns[-1] = ("user", f"{turns[-1][1]}\n\n{current_clean}")

    return [
        types.Content(role=role, parts=[types.Part.from_text(text=text)])
        for role, text in turns
    ]


class AIAgentService:
    """Generates VS Code support responses via the official Google Gemini API or local KB fallback."""

    def __init__(self):
        self.api_key = getattr(settings, "GEMINI_API_KEY", "")
        self.model = getattr(settings, "GEMINI_MODEL", "gemini-3.1-flash-lite")
        self.timeout_ms = int(getattr(settings, "GEMINI_TIMEOUT_MS", 20000))
        self.confidence_threshold = float(
            getattr(settings, "AI_HANDOFF_CONFIDENCE_THRESHOLD", 0.4)
        )
        self.max_context_messages = int(
            getattr(settings, "AI_MAX_CONTEXT_MESSAGES", 20)
        )

    def generate_reply(
        self,
        user_message: str,
        conversation_history: list[dict] | None = None,
    ) -> AIResponse:
        """
        Generate an AI reply for a VS Code support question.

        `conversation_history` is a list of dicts: `[{"role": "user"|"assistant"|"model", "content": "..."}]`.
        """
        history = (conversation_history or [])[-self.max_context_messages :]

        # 1. Explicit human handoff detection takes highest priority.
        wants_human, reason = detect_handoff_request(user_message)
        if wants_human:
            return AIResponse(
                content=(
                    "Of course! I'm connecting you with a human support agent right now. "
                    "Please hold on — an available agent will join this chat shortly."
                ),
                confidence=1.0,
                needs_handoff=True,
                handoff_reason=reason,
                provider="handoff_detector",
                metadata={"trigger": reason},
            )

        # 2. Use the official Google Gemini API (google-genai SDK) when GEMINI_API_KEY is configured.
        if self.api_key:
            try:
                return self._call_gemini(user_message, history)
            except Exception as exc:
                logger.warning("Gemini API call failed, falling back to local KB: %s", exc)

        # 3. Fallback to curated local VS Code knowledge base.
        return self._fallback_kb_response(user_message)

    def stream_reply(
        self,
        user_message: str,
        conversation_history: list[dict] | None = None,
    ) -> Iterator[tuple[str, AIResponse | None]]:
        """
        Yield `(delta_text, None)` chunks while generating, followed by a single
        `("", final_ai_response)` event containing the cleaned full text and handoff decision.
        """
        history = (conversation_history or [])[-self.max_context_messages :]

        # 1. Explicit human handoff detection takes highest priority.
        wants_human, reason = detect_handoff_request(user_message)
        if wants_human:
            reply_text = (
                "Of course! I'm connecting you with a human support agent right now. "
                "Please hold on — an available agent will join this chat shortly."
            )
            yield reply_text, None
            yield "", AIResponse(
                content=reply_text,
                confidence=1.0,
                needs_handoff=True,
                handoff_reason=reason,
                provider="handoff_detector",
                metadata={"trigger": reason},
            )
            return

        # 2. Stream via the official Google Gemini API (google-genai SDK) when configured.
        if self.api_key:
            emitted_any = False
            try:
                from google import genai
                from google.genai import types

                client = genai.Client(
                    api_key=self.api_key,
                    http_options=types.HttpOptions(timeout=self.timeout_ms),
                )

                kb_context = build_kb_context(user_message)
                system_instruction = STREAM_SYSTEM_PROMPT
                if kb_context:
                    system_instruction = (
                        f"{STREAM_SYSTEM_PROMPT}\n\n"
                        f"Relevant VS Code Knowledge Base Notes:\n{kb_context}"
                    )

                contents = _build_gemini_contents(history, user_message)
                config = types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.3,
                    max_output_tokens=700,
                )

                raw_chunks: list[str] = []
                # Buffer enough tail chars so a split [NEEDS_HANDOFF] marker is never flashed.
                pending = ""
                marker_len = len(LOW_CONFIDENCE_MARKER)

                for chunk in client.models.generate_content_stream(
                    model=self.model,
                    contents=contents,
                    config=config,
                ):
                    delta = getattr(chunk, "text", None) or ""
                    if not delta:
                        continue
                    raw_chunks.append(delta)
                    pending += delta
                    if len(pending) > marker_len:
                        emit = pending[:-marker_len]
                        pending = pending[-marker_len:]
                        if emit:
                            emitted_any = True
                            yield emit, None

                # Flush remaining buffer without the handoff marker.
                tail = pending.replace(LOW_CONFIDENCE_MARKER, "")
                if tail:
                    emitted_any = True
                    yield tail, None

                full_raw = "".join(raw_chunks)
                needs_handoff = LOW_CONFIDENCE_MARKER in full_raw
                clean_text = full_raw.replace(LOW_CONFIDENCE_MARKER, "").strip()
                if not clean_text:
                    clean_text = (
                        "I'm not fully sure how to resolve that issue. "
                        "Let me connect you with a human support agent who can help further."
                    )
                    needs_handoff = True
                    yield clean_text, None

                confidence = 0.25 if needs_handoff else 0.9
                yield "", AIResponse(
                    content=clean_text,
                    confidence=confidence,
                    needs_handoff=needs_handoff or (confidence < self.confidence_threshold),
                    handoff_reason="low_ai_confidence" if needs_handoff else None,
                    provider="gemini",
                    metadata={"model": self.model, "streamed": True},
                )
                return
            except Exception as exc:
                logger.warning("Gemini streaming failed, falling back to local KB: %s", exc)
                if emitted_any:
                    fallback_partial = "\n\n(Stream interrupted — connecting you to a human agent if needed.)"
                    yield fallback_partial, None

        # 3. Fallback to local VS Code knowledge base streamed in small chunks.
        fallback = self._fallback_kb_response(user_message)
        words = fallback.content.split(" ")
        chunk_size = 5
        for i in range(0, len(words), chunk_size):
            piece = " ".join(words[i : i + chunk_size])
            if i + chunk_size < len(words):
                piece += " "
            yield piece, None
        yield "", AIResponse(
            content=fallback.content,
            confidence=fallback.confidence,
            needs_handoff=fallback.needs_handoff,
            handoff_reason=fallback.handoff_reason,
            provider=fallback.provider,
            metadata={**fallback.metadata, "streamed": True},
        )

    def _call_gemini(self, user_message: str, history: list[dict]) -> AIResponse:
        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=self.api_key,
            http_options=types.HttpOptions(timeout=self.timeout_ms),
        )

        kb_context = build_kb_context(user_message)
        system_instruction = SYSTEM_PROMPT
        if kb_context:
            system_instruction = (
                f"{SYSTEM_PROMPT}\n\n"
                f"Relevant VS Code Knowledge Base Notes:\n{kb_context}"
            )

        contents = _build_gemini_contents(history, user_message)

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.3,
            max_output_tokens=700,
            response_mime_type="application/json",
            response_schema=SupportReplySchema,
        )

        response = client.models.generate_content(
            model=self.model,
            contents=contents,
            config=config,
        )

        parsed = getattr(response, "parsed", None)
        if isinstance(parsed, SupportReplySchema):
            result = parsed
        elif isinstance(parsed, dict):
            result = SupportReplySchema(**parsed)
        else:
            raw_text = (getattr(response, "text", None) or "").strip()
            result = SupportReplySchema(**json.loads(raw_text))

        reply_text = result.reply.strip()
        confidence = max(0.0, min(1.0, float(result.confidence)))
        needs_handoff = bool(result.needs_handoff) or (confidence < self.confidence_threshold)

        if not reply_text:
            reply_text = (
                "I'm not fully sure how to resolve that issue. "
                "Let me connect you with a human support agent who can help further."
            )
            needs_handoff = True
            confidence = 0.2

        handoff_reason = None
        if needs_handoff:
            handoff_reason = (result.handoff_reason or "low_ai_confidence").strip()

        return AIResponse(
            content=reply_text,
            confidence=round(confidence, 3),
            needs_handoff=needs_handoff,
            handoff_reason=handoff_reason,
            provider="gemini",
            metadata={"model": self.model},
        )

    def _fallback_kb_response(self, user_message: str) -> AIResponse:
        if GREETING_PATTERNS.match(user_message):
            return AIResponse(
                content=(
                    "Hi! I'm your VS Code Support Assistant. Ask me anything about "
                    "extensions, debugging, `settings.json`, Git, Python/JS setup, "
                    "Remote-SSH/WSL, terminal profiles, or performance — or let me know "
                    "if you'd like to talk to a human agent."
                ),
                confidence=0.95,
                needs_handoff=False,
                provider="fallback_kb",
                metadata={"topic": "greeting"},
            )

        if THANKS_PATTERNS.match(user_message):
            return AIResponse(
                content=(
                    "You're welcome! Let me know if there's anything else in VS Code "
                    "I can help you with."
                ),
                confidence=0.95,
                needs_handoff=False,
                provider="fallback_kb",
                metadata={"topic": "courtesy"},
            )

        matches = search_knowledge_base(user_message, top_k=2)
        if not matches:
            return AIResponse(
                content=(
                    "I'm not fully sure I have the right answer for that yet. "
                    "I'm transferring this chat to a human support agent who can assist you directly."
                ),
                confidence=0.2,
                needs_handoff=True,
                handoff_reason="low_ai_confidence",
                provider="fallback_kb",
                metadata={"topic": "unknown"},
            )

        best_article, confidence = matches[0]
        if confidence < self.confidence_threshold:
            return AIResponse(
                content=(
                    f"Here's the closest topic I found (**{best_article.title}**), "
                    "but I'm not fully confident it covers your exact issue:\n\n"
                    f"{best_article.answer}\n\n"
                    "I'm flagging this conversation for a human support agent so they can follow up with you."
                ),
                confidence=confidence,
                needs_handoff=True,
                handoff_reason="low_ai_confidence",
                provider="fallback_kb",
                metadata={"topic": best_article.topic},
            )

        return AIResponse(
            content=(
                f"**{best_article.title}**\n\n{best_article.answer}\n\n"
                "Let me know if you need more detail or if you'd like to connect with a human agent!"
            ),
            confidence=confidence,
            needs_handoff=False,
            provider="fallback_kb",
            metadata={"topic": best_article.topic},
        )


ai_agent_service = AIAgentService()
