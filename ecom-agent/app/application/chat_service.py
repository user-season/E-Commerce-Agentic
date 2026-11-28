"""Chat orchestration service coordinating LLM calls, allowlisted tools, streaming, and tracing."""

from __future__ import annotations

import asyncio
import inspect
import json
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any
from uuid import UUID, uuid4

from openai import APIConnectionError, APIStatusError, APITimeoutError, AsyncOpenAI

from app.application.prompts import SELLER_SYSTEM_PROMPT, SYSTEM_PROMPT
from app.application.response_builder import (
    FINAL_RESPONSE_FORMAT,
)
from app.application.response_builder import (
    build_comparison as _build_comparison,
)
from app.application.response_builder import (
    parse_final_answer as _parse_final_answer,
)
from app.application.streaming import JsonStringFieldStreamExtractor
from app.application.tool_execution import run_tool_batch
from app.application.tool_registry import ToolContext, ToolRegistry
from app.application.tools import DEFAULT_TOOL_REGISTRY, SELLER_TOOL_REGISTRY
from app.core.config import Settings
from app.domain.chat import (
    ChatMode,
    ChatResponse,
    ConversationDetail,
    ConversationState,
    ConversationSummary,
)
from app.infrastructure.catalog_client import (
    CatalogClient,
    CatalogNotFound,
    CatalogRequestError,
    CatalogUnavailable,
)
from app.infrastructure.conversation_store import (
    BackendConversationStore,
    ConversationStoreUnavailable,
)
from app.infrastructure.llm_gateway import (
    LLMCompletion,
    LLMGateway,
    LLMGatewayError,
    OpenAIResponsesGateway,
)
from app.infrastructure.telemetry import LoggingTraceExporter, TraceExporter, TurnTrace

logger = logging.getLogger(__name__)

__all__ = [
    "AssistantUnavailable",
    "ChatService",
    "ConversationNotFound",
]

class ConversationNotFound(RuntimeError):
    pass


class AssistantUnavailable(RuntimeError):
    pass


EventCallback = Callable[[dict[str, Any]], Awaitable[None]]


def _store_params(fn: Any) -> set[str]:
    try:
        return set(inspect.signature(fn).parameters)
    except (TypeError, ValueError):
        return set()


class ChatService:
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
        trace_exporter: TraceExporter | None = None,
    ):
        if llm is None:
            if openai is None:
                raise ValueError("Either 'llm' or 'openai' must be provided")
            llm = OpenAIResponsesGateway(openai)
        self.settings = settings
        self.openai = openai
        self.llm: LLMGateway = llm
        self.catalog = catalog
        self.store = store
        self.tools: ToolRegistry = tool_registry or DEFAULT_TOOL_REGISTRY
        self.seller_tools: ToolRegistry = seller_tool_registry or SELLER_TOOL_REGISTRY
        self.trace_exporter: TraceExporter = trace_exporter or LoggingTraceExporter()
        self._conversation_locks: dict[UUID, asyncio.Lock] = {}

    def _mode_config(self, mode: ChatMode) -> tuple[str, ToolRegistry]:
        if mode == "seller":
            return SELLER_SYSTEM_PROMPT, self.seller_tools
        return SYSTEM_PROMPT, self.tools

    async def _call_store(
        self,
        method_name: str,
        *args: Any,
        mode: ChatMode,
        access_token: str | None = None,
        expect_existing: bool | None = None,
        telemetry: dict[str, Any] | None = None,
    ) -> Any:
        fn = getattr(self.store, method_name)
        params = _store_params(fn)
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

    async def _report_error_telemetry(
        self,
        trace: TurnTrace,
        *,
        access_token: str | None,
    ) -> None:
        if not access_token or not hasattr(self.store, "record_telemetry"):
            return
        try:
            fn = self.store.record_telemetry
            if inspect.iscoroutinefunction(fn):
                await fn(trace.summary_dict(), access_token=access_token)
            else:
                await asyncio.to_thread(fn, trace.summary_dict(), access_token=access_token)
        except (RuntimeError, OSError, ValueError, TypeError) as exc:  # pragma: no cover - defensive guard
            logger.warning("Failed to report error telemetry: %s", type(exc).__name__)

    async def list_conversations(
        self,
        owner_id: UUID,
        *,
        limit: int = 20,
        mode: ChatMode = "customer",
        access_token: str | None = None,
    ) -> list[ConversationSummary]:
        return await self._call_store(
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
        *,
        message_limit: int = 100,
        mode: ChatMode = "customer",
        access_token: str | None = None,
    ) -> ConversationDetail | None:
        return await self._call_store(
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
        return await self._call_store(
            "delete_conversation",
            conversation_id,
            owner_id,
            mode=mode,
            access_token=access_token,
        )

    def _acquire_lock(self, conversation_id: UUID) -> asyncio.Lock:
        lock = self._conversation_locks.get(conversation_id)
        if lock is None:
            lock = asyncio.Lock()
            self._conversation_locks[conversation_id] = lock
        return lock

    def _release_lock_if_idle(self, conversation_id: UUID, lock: asyncio.Lock) -> None:
        if not lock.locked() and self._conversation_locks.get(conversation_id) is lock:
            self._conversation_locks.pop(conversation_id, None)

    async def _complete_llm_round(
        self,
        *,
        round_index: int,
        instructions: str,
        input_items: list[dict[str, Any]],
        tool_definitions: list[dict[str, Any]],
        trace: TurnTrace,
        tool_choice: str = "auto",
        on_event: EventCallback | None = None,
    ) -> LLMCompletion:
        started_offset = trace.offset_ms()
        started = time.monotonic()

        on_text_delta = None
        if on_event is not None:
            extractor = JsonStringFieldStreamExtractor(target_field="answer")

            async def _handle_delta(raw_delta: str) -> None:
                text_delta = extractor.feed(raw_delta)
                if text_delta:
                    await on_event({"event": "delta", "data": {"text": text_delta}})

            on_text_delta = _handle_delta

        try:
            completion = await self.llm.complete(
                model=self.settings.OPENAI_MODEL,
                instructions=instructions,
                input_items=list(input_items),
                tools=tool_definitions,
                text_format=FINAL_RESPONSE_FORMAT,
                tool_choice=tool_choice,
                on_text_delta=on_text_delta,
            )
        except LLMGatewayError as exc:
            trace.record_span(
                name=f"llm.round.{round_index}",
                kind="llm",
                started_offset_ms=started_offset,
                duration_ms=(time.monotonic() - started) * 1000,
                status="error",
                attributes={"tool_choice": tool_choice, "error": type(exc).__name__},
            )
            raise AssistantUnavailable(str(exc)) from exc

        usage = completion.usage
        trace.add_usage(
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cached_tokens=usage.cached_tokens,
        )
        tool_calls_count = sum(
            1 for item in completion.output if getattr(item, "type", None) == "function_call"
        )
        trace.record_span(
            name=f"llm.round.{round_index}",
            kind="llm",
            started_offset_ms=started_offset,
            duration_ms=(time.monotonic() - started) * 1000,
            status="ok",
            attributes={
                "tool_choice": tool_choice,
                "tool_calls": tool_calls_count,
                "input_tokens": usage.input_tokens,
                "output_tokens": usage.output_tokens,
                "cached_tokens": usage.cached_tokens,
            },
        )
        return completion

    async def _hydrate_verified_references(
        self,
        ctx: ToolContext,
        *,
        product_ids: list[UUID],
        shop_ids: list[UUID],
    ) -> None:
        """Hydrate verified IDs from prior-turn state when the model references them without re-fetching."""
        verified_product_ids = {
            *ctx.state.result_ids,
            *(item.id for item in ctx.state.recent_products),
        }
        if ctx.state.selected_product_id is not None:
            verified_product_ids.add(ctx.state.selected_product_id)

        missing_products = [
            pid for pid in dict.fromkeys(product_ids)
            if pid not in ctx.products and pid in verified_product_ids
        ][:5]
        if missing_products and hasattr(self.catalog, "get_product_detail"):
            async def _fetch_product(pid: UUID) -> None:
                try:
                    detail = await self.catalog.get_product_detail(str(pid))
                except (CatalogNotFound, CatalogRequestError, CatalogUnavailable):
                    return
                if detail.id == pid:
                    ctx.products[pid] = detail

            await asyncio.gather(*(_fetch_product(pid) for pid in missing_products))

        verified_shop_ids = {item.id for item in ctx.state.recent_shops}
        missing_shops = [
            sid for sid in dict.fromkeys(shop_ids)
            if sid not in ctx.shops and sid in verified_shop_ids
        ][:5]
        if missing_shops and hasattr(self.catalog, "get_shop_detail"):
            async def _fetch_shop(sid: UUID) -> None:
                try:
                    shop = await self.catalog.get_shop_detail(str(sid))
                except (CatalogNotFound, CatalogRequestError, CatalogUnavailable):
                    return
                if shop.id == sid:
                    ctx.shops[sid] = shop

            await asyncio.gather(*(_fetch_shop(sid) for sid in missing_shops))

    async def _run_tool_batch(
        self,
        calls: list[Any],
        ctx: ToolContext,
        trace: TurnTrace,
        *,
        registry: ToolRegistry,
        on_event: EventCallback | None = None,
    ) -> tuple[list[dict[str, Any]], list[str], int]:
        return await run_tool_batch(
            calls, ctx, trace, registry=registry, on_event=on_event,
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
        on_event: EventCallback | None = None,
    ) -> ChatResponse:
        instructions, active_registry = self._mode_config(mode)
        trace = TurnTrace(
            conversation_id=str(conversation_id),
            prompt_version=self.settings.PROMPT_VERSION,
            model=self.settings.OPENAI_MODEL,
            mode=mode,
        )

        if is_new:
            history = []
            state = ConversationState()
        else:
            loaded = await self._call_store(
                "load_context",
                conversation_id,
                owner_id,
                self.settings.MAX_HISTORY_MESSAGES,
                mode=mode,
                access_token=access_token,
            )
            if loaded is None:
                raise ConversationNotFound
            history, state = loaded
        ctx = ToolContext(
            catalog=self.catalog,
            state=state,
            products={},
            shops={},
            access_token=access_token,
        )
        input_items: list[dict[str, Any]] = [
            *({"role": turn.role, "content": turn.content} for turn in history),
            {"role": "user", "content": message},
            {
                "role": "system",
                "content": f"Current structured conversation state: {json.dumps(ctx.state.prompt_context(), ensure_ascii=False)}",
            },
        ]
        tool_definitions = active_registry.definitions()

        try:
            async with asyncio.timeout(self.settings.TURN_TIMEOUT_SECONDS):
                if on_event is not None:
                    await on_event({
                        "event": "status",
                        "data": {"stage": "thinking", "message": "Trợ lý đang phân tích yêu cầu…"},
                    })
                completion = await self._complete_llm_round(
                    round_index=0,
                    instructions=instructions,
                    input_items=input_items,
                    tool_definitions=tool_definitions,
                    trace=trace,
                    on_event=on_event,
                )

                for round_idx in range(1, self.settings.MAX_TOOL_ROUNDS + 1):
                    calls = [
                        item for item in completion.output
                        if getattr(item, "type", None) == "function_call"
                    ]
                    if not calls:
                        break
                    trace.tool_rounds += 1
                    outputs, round_tools, round_errors = await self._run_tool_batch(
                        calls, ctx, trace, registry=active_registry, on_event=on_event,
                    )
                    trace.tools_used.extend(round_tools)
                    trace.tool_errors += round_errors
                    input_items.extend(
                        item.model_dump(mode="json", exclude_none=True, exclude={"parsed_arguments"})
                        for item in completion.output
                    )
                    input_items.extend(outputs)
                    if on_event is not None:
                        await on_event({
                            "event": "status",
                            "data": {"stage": "synthesizing", "message": "Đang tổng hợp câu trả lời…"},
                        })
                    completion = await self._complete_llm_round(
                        round_index=round_idx,
                        instructions=instructions,
                        input_items=input_items,
                        tool_definitions=tool_definitions,
                        trace=trace,
                        on_event=on_event,
                    )
                else:
                    if any(getattr(item, "type", None) == "function_call" for item in completion.output):
                        logger.warning("Max tool rounds (%d) reached; forcing final answer", self.settings.MAX_TOOL_ROUNDS)
                        input_items.append({
                            "role": "system",
                            "content": "Tool call limit reached. Answer concisely using the information already gathered.",
                        })
                        completion = await self._complete_llm_round(
                            round_index=self.settings.MAX_TOOL_ROUNDS + 1,
                            instructions=instructions,
                            input_items=input_items,
                            tool_definitions=tool_definitions,
                            trace=trace,
                            tool_choice="none",
                            on_event=on_event,
                        )

            try:
                answer, product_ids, shop_ids, compare_ids, clarification = _parse_final_answer(
                    completion.output_text,
                )
            except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
                logger.warning("Invalid structured final answer: %s", exc)
                raise AssistantUnavailable("The assistant returned an invalid final answer") from exc
            if not answer:
                raise AssistantUnavailable("The assistant returned no answer")

            await self._hydrate_verified_references(
                ctx,
                product_ids=[*product_ids, *compare_ids],
                shop_ids=shop_ids,
            )
            selected_products = [ctx.products[pid] for pid in dict.fromkeys(product_ids) if pid in ctx.products]
            selected_shops = [ctx.shops[sid] for sid in dict.fromkeys(shop_ids) if sid in ctx.shops]
            comparison = _build_comparison(ctx.products, compare_ids)
            ctx.state = ctx.state.model_copy(update={"pending_clarification": clarification})
            trace.products_returned = len(selected_products)
            trace.shops_returned = len(selected_shops)
            try:
                await self._call_store(
                    "save_turn",
                    conversation_id,
                    owner_id,
                    message,
                    answer,
                    ctx.state,
                    mode=mode,
                    access_token=access_token,
                    expect_existing=not is_new,
                    telemetry=trace.summary_dict(),
                )
            except PermissionError as exc:
                raise ConversationNotFound from exc
            self.trace_exporter.export(trace)
            return ChatResponse(
                conversation_id=conversation_id,
                mode=mode,
                answer=answer,
                products=selected_products,
                shops=selected_shops,
                applied_filters=ctx.state.model_filters(),
                clarification=clarification,
                comparison=comparison,
            )
        except TimeoutError as exc:
            trace.status = "error"
            trace.error_type = "TimeoutError"
            self.trace_exporter.export(trace)
            await self._report_error_telemetry(trace, access_token=access_token)
            logger.warning(
                "Chat turn timed out after %.0fms (conversation=%s)",
                trace.offset_ms(),
                conversation_id,
            )
            raise AssistantUnavailable("The assistant timed out") from exc
        except Exception as exc:
            trace.status = "error"
            trace.error_type = type(exc).__name__
            self.trace_exporter.export(trace)
            await self._report_error_telemetry(trace, access_token=access_token)
            raise

    async def send(
        self,
        owner_id: UUID,
        message: str,
        conversation_id: UUID | None,
        *,
        mode: ChatMode = "customer",
        access_token: str | None = None,
    ) -> ChatResponse:
        is_new = conversation_id is None
        resolved_id = conversation_id or uuid4()
        lock = self._acquire_lock(resolved_id)
        try:
            async with lock:
                return await self._send_unlocked(
                    owner_id,
                    message,
                    resolved_id,
                    is_new=is_new,
                    mode=mode,
                    access_token=access_token,
                )
        finally:
            self._release_lock_if_idle(resolved_id, lock)

    async def send_stream(
        self,
        owner_id: UUID,
        message: str,
        conversation_id: UUID | None,
        *,
        mode: ChatMode = "customer",
        access_token: str | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()

        async def _emit(event: dict[str, Any]) -> None:
            await queue.put(event)

        async def _worker() -> None:
            is_new = conversation_id is None
            resolved_id = conversation_id or uuid4()
            lock = self._acquire_lock(resolved_id)
            try:
                async with lock:
                    result = await self._send_unlocked(
                        owner_id,
                        message,
                        resolved_id,
                        is_new=is_new,
                        mode=mode,
                        access_token=access_token,
                        on_event=_emit,
                    )
                await queue.put({"event": "done", "data": result.model_dump(mode="json")})
            except ConversationNotFound:
                await queue.put({"event": "error", "data": {"status": 404, "detail": "Conversation not found"}})
            except (ValueError, TypeError):
                await queue.put({
                    "event": "error",
                    "data": {"status": 502, "detail": "Assistant returned an invalid tool request"},
                })
            except CatalogUnavailable:
                await queue.put({
                    "event": "error",
                    "data": {"status": 503, "detail": "Product catalog is temporarily unavailable"},
                })
            except ConversationStoreUnavailable as exc:
                logger.warning("Conversation storage unavailable: %s", exc)
                await queue.put({
                    "event": "error",
                    "data": {"status": 503, "detail": "Conversation storage is temporarily unavailable"},
                })
            except (AssistantUnavailable, APIConnectionError, APIStatusError, APITimeoutError, RuntimeError) as exc:
                logger.warning("Streamed assistant call failed: %s", type(exc).__name__)
                await queue.put({
                    "event": "error",
                    "data": {"status": 503, "detail": "Assistant is temporarily unavailable"},
                })
            finally:
                self._release_lock_if_idle(resolved_id, lock)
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
