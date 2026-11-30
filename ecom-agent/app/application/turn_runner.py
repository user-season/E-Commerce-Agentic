"""Single-turn LLM <-> Tool execution loop with SSE streaming, grounding, and middleware hooks."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable, Sequence
from typing import Any
from uuid import UUID

from app.application.agent_profiles import AgentProfile
from app.application.hydration import build_comparison, hydrate_verified_references
from app.application.middlewares.intent_router import scope_tools_for_message
from app.application.ports import TurnMiddleware
from app.application.response_builder import parse_final_answer
from app.application.streaming import JsonStringFieldStreamExtractor
from app.application.tool_execution import run_tool_batch
from app.application.tool_registry import ToolContext
from app.core.config import Settings
from app.core.errors import AssistantUnavailable
from app.domain.chat import ChatResponse, ConversationState, PageContext, StoredMessage
from app.infrastructure.llm_gateway import LLMCompletion, LLMGateway, LLMGatewayError
from app.infrastructure.telemetry import TurnTrace

logger = logging.getLogger(__name__)
EventCallback = Callable[[dict[str, Any]], Awaitable[None]]


class TurnRunner:
    """Executes one assistant turn: LLM loop -> tool batches -> parse -> verified hydration."""

    def __init__(
        self,
        *,
        settings: Settings,
        llm: LLMGateway,
        catalog: Any,
        middlewares: Sequence[TurnMiddleware] = (),
        enable_intent_routing: bool = False,
    ) -> None:
        self.settings = settings
        self.llm = llm
        self.catalog = catalog
        self.middlewares = tuple(middlewares)
        self.enable_intent_routing = enable_intent_routing

    async def _complete_llm_round(
        self,
        *,
        round_index: int,
        profile: AgentProfile,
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
                instructions=profile.system_prompt,
                input_items=list(input_items),
                tools=tool_definitions,
                text_format=profile.response_format,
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

    async def execute(
        self,
        *,
        conversation_id: UUID,
        profile: AgentProfile,
        message: str,
        history: list[StoredMessage],
        state: ConversationState,
        trace: TurnTrace,
        access_token: str | None = None,
        page_context: PageContext | None = None,
        on_event: EventCallback | None = None,
    ) -> tuple[ChatResponse, ConversationState]:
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
                "content": (
                    "Current structured conversation state: "
                    f"{json.dumps(ctx.state.prompt_context(), ensure_ascii=False)}"
                ),
            },
        ]
        for middleware in self.middlewares:
            try:
                input_items = await middleware.before_turn(
                    mode=profile.mode,  # type: ignore[arg-type]
                    message=message,
                    state=ctx.state,
                    input_items=input_items,
                    page_context=page_context,
                )
            except TypeError:
                input_items = await middleware.before_turn(
                    mode=profile.mode,  # type: ignore[arg-type]
                    message=message,
                    state=ctx.state,
                    input_items=input_items,
                )

        active_registry = (
            scope_tools_for_message(
                mode=profile.mode,  # type: ignore[arg-type]
                message=message,
                state=ctx.state,
                registry=profile.tool_registry,
            )
            if self.enable_intent_routing
            else profile.tool_registry
        )
        tool_definitions = active_registry.definitions()
        max_rounds = (
            profile.max_tool_rounds
            if profile.max_tool_rounds is not None
            else self.settings.MAX_TOOL_ROUNDS
        )

        async with asyncio.timeout(self.settings.TURN_TIMEOUT_SECONDS):
            if on_event is not None:
                await on_event({
                    "event": "status",
                    "data": {"stage": "thinking", "message": "Trợ lý đang phân tích yêu cầu…"},
                })
            completion = await self._complete_llm_round(
                round_index=0,
                profile=profile,
                input_items=input_items,
                tool_definitions=tool_definitions,
                trace=trace,
                on_event=on_event,
            )

            for round_idx in range(1, max_rounds + 1):
                calls = [
                    item for item in completion.output
                    if getattr(item, "type", None) == "function_call"
                ]
                if not calls:
                    break
                trace.tool_rounds += 1
                outputs, round_tools, round_errors = await run_tool_batch(
                    calls,
                    ctx,
                    trace,
                    registry=profile.tool_registry,
                    on_event=on_event,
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
                    profile=profile,
                    input_items=input_items,
                    tool_definitions=tool_definitions,
                    trace=trace,
                    on_event=on_event,
                )
            else:
                if any(getattr(item, "type", None) == "function_call" for item in completion.output):
                    logger.warning("Max tool rounds (%d) reached; forcing final answer", max_rounds)
                    input_items.append({
                        "role": "system",
                        "content": "Tool call limit reached. Answer concisely using the information already gathered.",
                    })
                    completion = await self._complete_llm_round(
                        round_index=max_rounds + 1,
                        profile=profile,
                        input_items=input_items,
                        tool_definitions=tool_definitions,
                        trace=trace,
                        tool_choice="none",
                        on_event=on_event,
                    )

        try:
            answer, product_ids, shop_ids, compare_ids, clarification = parse_final_answer(
                completion.output_text,
            )
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            logger.warning("Invalid structured final answer: %s", exc)
            raise AssistantUnavailable("The assistant returned an invalid final answer") from exc
        if not answer:
            raise AssistantUnavailable("The assistant returned no answer")

        await hydrate_verified_references(
            self.catalog,
            ctx,
            product_ids=[*product_ids, *compare_ids],
            shop_ids=shop_ids,
        )
        selected_products = [ctx.products[pid] for pid in dict.fromkeys(product_ids) if pid in ctx.products]
        selected_shops = [ctx.shops[sid] for sid in dict.fromkeys(shop_ids) if sid in ctx.shops]
        comparison = build_comparison(ctx.products, compare_ids)
        next_state = ctx.state.model_copy(update={"pending_clarification": clarification})
        trace.products_returned = len(selected_products)
        trace.shops_returned = len(selected_shops)

        response = ChatResponse(
            conversation_id=conversation_id,
            mode=profile.mode,  # type: ignore[arg-type]
            trace_id=trace.trace_id,
            answer=answer,
            products=selected_products,
            shops=selected_shops,
            applied_filters=next_state.model_filters(),
            clarification=clarification,
            comparison=comparison,
            pending_action=ctx.pending_action,
        )
        for middleware in self.middlewares:
            response = await middleware.after_response(
                mode=profile.mode,  # type: ignore[arg-type]
                response=response,
                trace=trace,
            )
        return response, next_state
