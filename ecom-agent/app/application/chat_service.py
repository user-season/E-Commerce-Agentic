"""Chat service facade coordinating conversation persistence, locking, profiles, and TurnRunner."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Sequence
from typing import Any
from uuid import UUID, uuid4

from openai import AsyncOpenAI

from app.application.agent_profiles import (
    AgentProfileRegistry,
    build_default_profile_registry,
)
from app.application.guest_chat import run_guest_turn, stream_guest_turn
from app.application.ports import (
    ConversationLockManager,
    ConversationStoreAdapter,
    InMemoryConversationLockManager,
    TurnMiddleware,
)
from app.application.tool_registry import ToolRegistry
from app.application.turn_runner import EventCallback, TurnRunner
from app.core.config import Settings
from app.core.errors import AssistantUnavailable, ConversationNotFound, map_service_error
from app.domain.chat import (
    ChatMode,
    ChatResponse,
    ConversationDetail,
    ConversationState,
    ConversationSummary,
    PageContext,
    StoredMessage,
)
from app.infrastructure.catalog_client import CatalogClient
from app.infrastructure.conversation_store import BackendConversationStore
from app.infrastructure.llm_gateway import LLMGateway, OpenAIResponsesGateway
from app.infrastructure.telemetry import LoggingTraceExporter, TraceExporter, TurnTrace

logger = logging.getLogger(__name__)

__all__ = [
    "AssistantUnavailable",
    "ChatService",
    "ConversationNotFound",
]


class ChatService:
    """High-level orchestrator for chat turns, streaming, and conversation CRUD."""

    def __init__(
        self,
        settings: Settings,
        openai: AsyncOpenAI | Any | None = None,
        catalog: CatalogClient | Any = None,
        store: BackendConversationStore | Any = None,
        *,
        llm: LLMGateway | None = None,
        tool_registry: ToolRegistry | None = None,
        seller_tool_registry: ToolRegistry | None = None,
        profile_registry: AgentProfileRegistry | None = None,
        lock_manager: ConversationLockManager | None = None,
        middlewares: Sequence[TurnMiddleware] = (),
        trace_exporter: TraceExporter | None = None,
        enable_intent_routing: bool = False,
    ) -> None:
        if llm is None:
            if openai is None:
                raise ValueError("Either 'llm' or 'openai' must be provided")
            llm = OpenAIResponsesGateway(openai)
        self.settings = settings
        self.openai = openai
        self.llm: LLMGateway = llm
        self.catalog = catalog
        self.store = store
        self._store = ConversationStoreAdapter(store)
        self.profiles: AgentProfileRegistry = profile_registry or build_default_profile_registry(
            customer_tools=tool_registry,
            seller_tools=seller_tool_registry,
        )
        self.tools: ToolRegistry = self.profiles.resolve("customer").tool_registry
        self.seller_tools: ToolRegistry = self.profiles.resolve("seller").tool_registry
        self.lock_manager: ConversationLockManager = lock_manager or InMemoryConversationLockManager()
        self.trace_exporter: TraceExporter = trace_exporter or LoggingTraceExporter()
        self.turn_runner = TurnRunner(
            settings=settings,
            llm=llm,
            catalog=catalog,
            middlewares=middlewares,
            enable_intent_routing=enable_intent_routing,
        )

    async def list_conversations(
        self,
        owner_id: UUID,
        *,
        limit: int = 20,
        mode: ChatMode = "customer",
        access_token: str | None = None,
    ) -> list[ConversationSummary]:
        return await self._store.list_conversations(
            owner_id,
            limit,
            mode=mode,
            access_token=access_token,
        )

    async def get_conversation(
        self,
        conversation_id: UUID,
        owner_id: UUID,
        *,
        message_limit: int = 100,
        mode: ChatMode = "customer",
        access_token: str | None = None,
    ) -> ConversationDetail | None:
        return await self._store.get_conversation(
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
        return await self._store.delete_conversation(
            conversation_id,
            owner_id,
            mode=mode,
            access_token=access_token,
        )

    async def _send_unlocked(
        self,
        owner_id: UUID,
        message: str,
        conversation_id: UUID,
        *,
        is_new: bool,
        mode: ChatMode = "customer",
        access_token: str | None = None,
        page_context: PageContext | None = None,
        on_event: EventCallback | None = None,
    ) -> ChatResponse:
        profile = self.profiles.resolve(mode)
        trace = TurnTrace(
            conversation_id=str(conversation_id),
            prompt_version=self.settings.PROMPT_VERSION,
            model=self.settings.OPENAI_MODEL,
            mode=mode,
        )

        if is_new:
            history, state = [], ConversationState()
        else:
            loaded = await self._store.load_context(
                conversation_id, owner_id, self.settings.MAX_HISTORY_MESSAGES,
                mode=mode, access_token=access_token,
            )
            if loaded is None:
                raise ConversationNotFound
            history, state = loaded

        try:
            response, next_state = await self.turn_runner.execute(
                conversation_id=conversation_id,
                profile=profile,
                message=message,
                history=history,
                state=state,
                trace=trace,
                access_token=access_token,
                page_context=page_context,
                on_event=on_event,
            )
            try:
                await self._store.save_turn(
                    conversation_id, owner_id, message, response.answer, next_state,
                    mode=mode, access_token=access_token,
                    expect_existing=not is_new, telemetry=trace.summary_dict(),
                )
            except PermissionError as exc:
                raise ConversationNotFound from exc
            self.trace_exporter.export(trace)
            return response
        except TimeoutError as exc:
            trace.status, trace.error_type = "error", "TimeoutError"
            self.trace_exporter.export(trace)
            await self._store.report_error_telemetry(trace, access_token=access_token)
            logger.warning("Chat turn timed out after %.0fms (conversation=%s)", trace.offset_ms(), conversation_id)
            raise AssistantUnavailable("The assistant timed out") from exc
        except Exception as exc:
            trace.status, trace.error_type = "error", type(exc).__name__
            self.trace_exporter.export(trace)
            await self._store.report_error_telemetry(trace, access_token=access_token)
            raise

    async def send(
        self,
        owner_id: UUID,
        message: str,
        conversation_id: UUID | None,
        *,
        mode: ChatMode = "customer",
        access_token: str | None = None,
        page_context: PageContext | None = None,
    ) -> ChatResponse:
        is_new = conversation_id is None
        resolved_id = conversation_id or uuid4()
        async with self.lock_manager.lock(resolved_id):
            return await self._send_unlocked(
                owner_id, message, resolved_id, is_new=is_new,
                mode=mode, access_token=access_token, page_context=page_context,
            )

    async def send_stream(
        self,
        owner_id: UUID,
        message: str,
        conversation_id: UUID | None,
        *,
        mode: ChatMode = "customer",
        access_token: str | None = None,
        page_context: PageContext | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()

        async def _emit(event: dict[str, Any]) -> None:
            await queue.put(event)

        async def _worker() -> None:
            is_new = conversation_id is None
            resolved_id = conversation_id or uuid4()
            try:
                async with self.lock_manager.lock(resolved_id):
                    result = await self._send_unlocked(
                        owner_id, message, resolved_id, is_new=is_new,
                        mode=mode, access_token=access_token,
                        page_context=page_context, on_event=_emit,
                    )
                await queue.put({"event": "done", "data": result.model_dump(mode="json")})
            except Exception as exc:
                mapped = map_service_error(exc, include_runtime_error=True)
                if mapped is None:
                    raise
                status_code, detail = mapped
                await queue.put({"event": "error", "data": {"status": status_code, "detail": detail}})
            finally:
                await queue.put(None)

        task = asyncio.create_task(_worker())
        try:
            while True:
                item = await queue.get()
                if item is None:
                    break
                yield item
        finally:
            if not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

    async def send_guest(
        self, message: str, history: list[StoredMessage], *, page_context: PageContext | None = None,
    ) -> ChatResponse:
        return await run_guest_turn(
            settings=self.settings, profiles=self.profiles, turn_runner=self.turn_runner,
            trace_exporter=self.trace_exporter, message=message, history=history, page_context=page_context,
        )

    def send_guest_stream(
        self, message: str, history: list[StoredMessage], *, page_context: PageContext | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        return stream_guest_turn(
            settings=self.settings, profiles=self.profiles, turn_runner=self.turn_runner,
            trace_exporter=self.trace_exporter, message=message, history=history, page_context=page_context,
        )
