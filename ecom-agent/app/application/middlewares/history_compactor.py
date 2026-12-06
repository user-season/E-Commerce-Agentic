"""Rolling history compactor injecting backend-persisted summary & pinned facts into turns."""

from __future__ import annotations

from typing import Any

from app.domain.chat import ChatMode, ChatResponse, ConversationState, PageContext
from app.infrastructure.telemetry import TurnTrace


class HistoryCompactorMiddleware:
    """Injects persisted `running_summary`/`pinned_facts` and bounds recent raw turns."""

    def __init__(self, *, keep_recent: int = 8, snippet_chars: int = 120) -> None:
        self.keep_recent = max(4, keep_recent)
        self.snippet_chars = max(40, snippet_chars)

    def _build_memory_block(self, state: ConversationState) -> str | None:
        parts: list[str] = []
        if state.running_summary.strip():
            parts.append(f"Conversation summary so far:\n{state.running_summary.strip()}")
        if state.pinned_facts:
            facts = "\n".join(f"- {fact}" for fact in state.pinned_facts)
            parts.append(f"Key user preferences & constraints from this chat:\n{facts}")
        return "\n\n".join(parts) if parts else None

    async def before_turn(
        self,
        *,
        mode: ChatMode,
        message: str,
        state: ConversationState,
        input_items: list[dict[str, Any]],
        page_context: PageContext | None = None,
    ) -> list[dict[str, Any]]:
        conversational = [
            item for item in input_items if item.get("role") in ("user", "assistant")
        ]
        non_conversational = [
            item for item in input_items if item.get("role") not in ("user", "assistant")
        ]
        memory_block = self._build_memory_block(state)

        # Keep the latest user message + `keep_recent` prior turns verbatim.
        if len(conversational) <= self.keep_recent + 1:
            if memory_block is None:
                return input_items
            return [{"role": "system", "content": memory_block}, *conversational, *non_conversational]

        recent = conversational[-(self.keep_recent + 1) :]
        if memory_block is not None:
            return [{"role": "system", "content": memory_block}, *recent, *non_conversational]

        # Extractive fallback when no persisted semantic summary exists yet.
        older = conversational[: -(self.keep_recent + 1)]
        bullets: list[str] = []
        for turn in older[-8:]:
            role_label = "User" if turn.get("role") == "user" else "Assistant"
            text = " ".join(str(turn.get("content") or "").split())[: self.snippet_chars]
            if text:
                bullets.append(f"- {role_label}: {text}")
        summary_item = {
            "role": "system",
            "content": "Summary of earlier conversation turns:\n" + "\n".join(bullets),
        }
        return [summary_item, *recent, *non_conversational]

    async def after_response(
        self,
        *,
        mode: ChatMode,
        response: ChatResponse,
        trace: TurnTrace,
    ) -> ChatResponse:
        return response
