"""Rolling history compactor keeping long conversations within a tight token budget."""

from __future__ import annotations

from typing import Any

from app.domain.chat import ChatMode, ChatResponse, ConversationState, PageContext
from app.infrastructure.telemetry import TurnTrace


class HistoryCompactorMiddleware:
    """Compresses older history turns into a compact summary when exceeding `keep_recent`."""

    def __init__(self, *, keep_recent: int = 8, snippet_chars: int = 120) -> None:
        self.keep_recent = max(4, keep_recent)
        self.snippet_chars = max(40, snippet_chars)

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
        # Keep the latest user message + `keep_recent` prior turns intact.
        if len(conversational) <= self.keep_recent + 1:
            return input_items

        non_conversational = [
            item for item in input_items if item.get("role") not in ("user", "assistant")
        ]
        older = conversational[: -(self.keep_recent + 1)]
        recent = conversational[-(self.keep_recent + 1) :]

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
