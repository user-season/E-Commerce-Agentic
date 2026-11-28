"""Application-layer ports (Protocols) and lightweight adapters for decoupling infrastructure."""

from __future__ import annotations

import asyncio
import inspect
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any, Protocol
from uuid import UUID

from app.domain.chat import (
    ChatMode,
    ChatResponse,
    ConversationDetail,
    ConversationState,
    ConversationSummary,
    StoredMessage,
)
from app.infrastructure.telemetry import TurnTrace

logger = logging.getLogger(__name__)


class ConversationLockManager(Protocol):
    """Per-conversation serialization lock (swap in-memory for Redis when scaling out)."""

    def lock(self, conversation_id: UUID) -> Any: ...


class InMemoryConversationLockManager:
    """Single-process asyncio lock registry with automatic cleanup when idle."""

    def __init__(self) -> None:
        self._locks: dict[UUID, asyncio.Lock] = {}

    @asynccontextmanager
    async def lock(self, conversation_id: UUID) -> AsyncIterator[None]:
        conv_lock = self._locks.get(conversation_id)
        if conv_lock is None:
            conv_lock = asyncio.Lock()
            self._locks[conversation_id] = conv_lock
        try:
            async with conv_lock:
                yield
        finally:
            if not conv_lock.locked() and self._locks.get(conversation_id) is conv_lock:
                self._locks.pop(conversation_id, None)


class TurnMiddleware(Protocol):
    """Extension hook seam for guardrails, intent routing, page context, or HITL proposals."""

    async def before_turn(
        self,
        *,
        mode: ChatMode,
        message: str,
        state: ConversationState,
        input_items: list[dict[str, Any]],
    ) -> list[dict[str, Any]]: ...

    async def after_response(
        self,
        *,
        mode: ChatMode,
        response: ChatResponse,
        trace: TurnTrace,
    ) -> ChatResponse: ...


def _callable_params(fn: Any) -> set[str]:
    try:
        return set(inspect.signature(fn).parameters)
    except (TypeError, ValueError):
        return set()


class ConversationStoreAdapter:
    """Normalizes async BackendConversationStore and sync test doubles behind one async interface."""

    def __init__(self, store: Any) -> None:
        self.raw = store

    async def _invoke(
        self,
        method_name: str,
        *args: Any,
        mode: ChatMode,
        access_token: str | None = None,
        expect_existing: bool | None = None,
        telemetry: dict[str, Any] | None = None,
    ) -> Any:
        fn = getattr(self.raw, method_name)
        params = _callable_params(fn)
        kwargs: dict[str, Any] = {}
        if "mode" in params:
            kwargs["mode"] = mode
        if "access_token" in params:
            kwargs["access_token"] = access_token
        if expect_existing is not None and "expect_existing" in params:
            kwargs["expect_existing"] = expect_existing
        if telemetry is not None and "telemetry" in params:
            kwargs["telemetry"] = telemetry
        if inspect.iscoroutinefunction(fn):
            return await fn(*args, **kwargs)
        result = await asyncio.to_thread(fn, *args, **kwargs)
        if inspect.isawaitable(result):
            return await result
        return result

    async def load_context(
        self,
        conversation_id: UUID,
        owner_id: UUID,
        limit: int,
        *,
        mode: ChatMode = "customer",
        access_token: str | None = None,
    ) -> tuple[list[StoredMessage], ConversationState] | None:
        return await self._invoke(
            "load_context",
            conversation_id,
            owner_id,
            limit,
            mode=mode,
            access_token=access_token,
        )

    async def save_turn(
        self,
        conversation_id: UUID,
        owner_id: UUID,
        user_message: str,
        answer: str,
        state: ConversationState,
        *,
        mode: ChatMode = "customer",
        access_token: str | None = None,
        expect_existing: bool = False,
        telemetry: dict[str, Any] | None = None,
    ) -> None:
        await self._invoke(
            "save_turn",
            conversation_id,
            owner_id,
            user_message,
            answer,
            state,
            mode=mode,
            access_token=access_token,
            expect_existing=expect_existing,
            telemetry=telemetry,
        )

    async def list_conversations(
        self,
        owner_id: UUID,
        limit: int = 20,
        *,
        mode: ChatMode = "customer",
        access_token: str | None = None,
    ) -> list[ConversationSummary]:
        return await self._invoke(
            "list_conversations",
            owner_id,
            limit,
            mode=mode,
            access_token=access_token,
        )

    async def get_conversation(
        self,
        conversation_id: UUID,
        owner_id: UUID,
        message_limit: int = 100,
        *,
        mode: ChatMode = "customer",
        access_token: str | None = None,
    ) -> ConversationDetail | None:
        return await self._invoke(
            "get_conversation",
            conversation_id,
            owner_id,
            message_limit,
            mode=mode,
            access_token=access_token,
        )

    async def delete_conversation(
        self,
        conversation_id: UUID,
        owner_id: UUID,
        *,
        mode: ChatMode = "customer",
        access_token: str | None = None,
    ) -> bool:
        return await self._invoke(
            "delete_conversation",
            conversation_id,
            owner_id,
            mode=mode,
            access_token=access_token,
        )

    async def report_error_telemetry(
        self,
        trace: TurnTrace,
        *,
        access_token: str | None,
    ) -> None:
        if not access_token or not hasattr(self.raw, "record_telemetry"):
            return
        try:
            fn = self.raw.record_telemetry
            if inspect.iscoroutinefunction(fn):
                await fn(trace.summary_dict(), access_token=access_token)
            else:
                await asyncio.to_thread(fn, trace.summary_dict(), access_token=access_token)
        except (RuntimeError, OSError, ValueError, TypeError) as exc:  # pragma: no cover - defensive guard
            logger.warning("Failed to report error telemetry: %s", type(exc).__name__)
