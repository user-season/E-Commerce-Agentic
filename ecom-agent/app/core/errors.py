"""Domain/service exceptions and centralized HTTP/SSE status mapping."""

from __future__ import annotations

from openai import APIConnectionError, APIStatusError, APITimeoutError

from app.infrastructure.backend.errors import CatalogUnavailable
from app.infrastructure.conversation_store import ConversationStoreUnavailable


class ConversationNotFound(RuntimeError):
    """Raised when a requested conversation does not exist or does not belong to the user."""


class AssistantUnavailable(RuntimeError):
    """Raised when the LLM provider or assistant orchestration cannot complete a turn."""


def map_service_error(
    exc: Exception,
    *,
    include_runtime_error: bool = False,
) -> tuple[int, str] | None:
    """Map known assistant service exceptions to `(http_status, public_detail)`."""
    if isinstance(exc, ConversationNotFound):
        return 404, "Conversation not found"
    if isinstance(exc, (ValueError, TypeError)):
        return 502, "Assistant returned an invalid tool request"
    if isinstance(exc, CatalogUnavailable):
        return 503, "Product catalog is temporarily unavailable"
    if isinstance(exc, ConversationStoreUnavailable):
        return 503, "Conversation storage is temporarily unavailable"
    unavailable_types: tuple[type[Exception], ...] = (
        AssistantUnavailable,
        APIConnectionError,
        APIStatusError,
        APITimeoutError,
    )
    if include_runtime_error:
        unavailable_types = (*unavailable_types, RuntimeError)
    if isinstance(exc, unavailable_types):
        return 503, "Assistant is temporarily unavailable"
    return None
