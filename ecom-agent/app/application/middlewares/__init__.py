"""Default TurnMiddleware pipeline for page context, guardrails, and history compaction."""

from __future__ import annotations

from app.application.middlewares.guardrails import GuardrailsMiddleware
from app.application.middlewares.history_compactor import HistoryCompactorMiddleware
from app.application.middlewares.intent_router import scope_tools_for_message
from app.application.middlewares.page_context import PageContextMiddleware
from app.application.middlewares.scope_guard import (
    build_off_topic_response,
    detect_off_topic_refusal,
    get_off_topic_refusal,
)

__all__ = [
    "GuardrailsMiddleware",
    "HistoryCompactorMiddleware",
    "PageContextMiddleware",
    "build_default_middlewares",
    "build_off_topic_response",
    "detect_off_topic_refusal",
    "get_off_topic_refusal",
    "scope_tools_for_message",
]


def build_default_middlewares() -> tuple[object, ...]:
    return (
        HistoryCompactorMiddleware(keep_recent=8),
        PageContextMiddleware(),
        GuardrailsMiddleware(),
    )
