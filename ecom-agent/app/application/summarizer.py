"""Rolling semantic summarizer for long single-conversation chats (state persisted by ecom-backend)."""

from __future__ import annotations

import json
import logging
from typing import Any

from app.domain.chat import ConversationState, StoredMessage
from app.infrastructure.llm_gateway import LLMGateway, LLMGatewayError

logger = logging.getLogger(__name__)

SUMMARY_RESPONSE_FORMAT: dict[str, Any] = {
    "format": {
        "type": "json_schema",
        "name": "conversation_summary",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "running_summary": {"type": "string"},
                "pinned_facts": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["running_summary", "pinned_facts"],
            "additionalProperties": False,
        },
    }
}

_SUMMARY_INSTRUCTIONS = (
    "You maintain concise Vietnamese memory for a single ongoing e-commerce chat. "
    "Merge the previous running_summary, existing pinned_facts, and the newly folded messages "
    "into an updated running_summary (max 900 chars) and pinned_facts (max 10 short bullet facts). "
    "Preserve durable constraints from this conversation: sizes, colors, budget, recipient/use-case, "
    "brand preferences, or active order/shop context. Drop stale greetings and redundant chatter. "
    "Never invent facts not present in the transcript."
)


def _fallback_fold(
    existing_summary: str,
    to_fold: list[StoredMessage],
) -> str:
    bullets = [
        f"- {'Khách' if m.role == 'user' else 'Trợ lý'}: {' '.join(m.content.split())[:120]}"
        for m in to_fold
        if m.content.strip()
    ]
    merged = "\n".join(part for part in (existing_summary.strip(), "\n".join(bullets)) if part)
    return merged[-1500:]


class ConversationSummarizer:
    """Folds older messages in a long conversation into `ConversationState` for backend storage."""

    def __init__(
        self,
        llm: LLMGateway,
        *,
        model: str,
        keep_recent: int = 8,
        batch_size: int = 4,
    ) -> None:
        self._llm = llm
        self._model = model
        self.keep_recent = max(4, keep_recent)
        self.batch_size = max(2, batch_size)

    def _build_prompt_payload(
        self,
        state: ConversationState,
        to_fold: list[StoredMessage],
    ) -> str:
        lines = []
        if state.running_summary:
            lines.append(f"Previous running_summary:\n{state.running_summary}")
        if state.pinned_facts:
            facts_text = "\n".join(f"- {fact}" for fact in state.pinned_facts)
            lines.append(f"Existing pinned_facts:\n{facts_text}")
        transcript = "\n".join(
            f"- {m.role}: {' '.join(m.content.split())[:400]}"
            for m in to_fold
        )
        lines.append(f"Newly folded messages:\n{transcript}")
        return "\n\n".join(lines)

    async def maybe_summarize(
        self,
        *,
        history: list[StoredMessage],
        user_message: str,
        answer: str,
        state: ConversationState,
    ) -> ConversationState:
        """Update `running_summary` & `pinned_facts` when enough older messages fall outside `keep_recent`."""
        new_total = max(state.total_messages_count, len(history)) + 2
        target_covered = max(0, new_total - self.keep_recent)
        newly_dropped = target_covered - state.summarized_messages

        if newly_dropped < self.batch_size:
            return state.model_copy(update={"total_messages_count": new_total})

        full_turns = [
            *history,
            StoredMessage(role="user", content=user_message),
            StoredMessage(role="assistant", content=answer),
        ]
        fold_end = max(0, len(full_turns) - self.keep_recent)
        fold_start = max(0, fold_end - newly_dropped)
        to_fold = full_turns[fold_start:fold_end]
        if not to_fold:
            return state.model_copy(
                update={
                    "summarized_messages": target_covered,
                    "total_messages_count": new_total,
                }
            )

        summary_text = state.running_summary
        pinned_facts = list(state.pinned_facts)
        try:
            completion = await self._llm.complete(
                model=self._model,
                instructions=_SUMMARY_INSTRUCTIONS,
                input_items=[{"role": "user", "content": self._build_prompt_payload(state, to_fold)}],
                tools=[],
                text_format=SUMMARY_RESPONSE_FORMAT,
                tool_choice="none",
            )
            parsed = json.loads(completion.output_text)
            if isinstance(parsed, dict):
                raw_summary = str(parsed.get("running_summary") or "").strip()
                raw_facts = parsed.get("pinned_facts")
                if raw_summary:
                    summary_text = raw_summary[:1800]
                if isinstance(raw_facts, list):
                    pinned_facts = [
                        str(item).strip()[:160]
                        for item in raw_facts
                        if isinstance(item, str) and item.strip()
                    ][:12]
        except (LLMGatewayError, ValueError, TypeError, json.JSONDecodeError) as exc:
            logger.warning("Rolling conversation summary failed; using extractive fallback: %s", exc)
            summary_text = _fallback_fold(state.running_summary, to_fold)

        return state.model_copy(
            update={
                "running_summary": summary_text,
                "pinned_facts": pinned_facts,
                "summarized_messages": target_covered,
                "total_messages_count": new_total,
            }
        )
