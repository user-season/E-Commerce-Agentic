"""Stateless/ephemeral guest chat execution reusing TurnRunner with public tools only."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from typing import Any
from uuid import uuid4

from app.application.agent_profiles import AgentProfileRegistry
from app.application.turn_runner import EventCallback, TurnRunner
from app.core.config import Settings
from app.core.errors import AssistantUnavailable, map_service_error
from app.domain.chat import ChatResponse, ConversationState, PageContext, StoredMessage
from app.infrastructure.telemetry import TraceExporter, TurnTrace

logger = logging.getLogger(__name__)


async def run_guest_turn(
    *,
    settings: Settings,
    profiles: AgentProfileRegistry,
    turn_runner: TurnRunner,
    trace_exporter: TraceExporter,
    message: str,
    history: list[StoredMessage],
    page_context: PageContext | None = None,
    on_event: EventCallback | None = None,
) -> ChatResponse:
    profile = profiles.resolve("guest")
    conversation_id = uuid4()
    trace = TurnTrace(
        conversation_id=str(conversation_id),
        prompt_version=settings.PROMPT_VERSION,
        model=settings.OPENAI_MODEL,
        mode="guest",
    )
    try:
        response, _ = await turn_runner.execute(
            conversation_id=conversation_id,
            profile=profile,
            message=message,
            history=history[-10:],
            state=ConversationState(),
            trace=trace,
            access_token=None,
            page_context=page_context,
            on_event=on_event,
        )
        trace_exporter.export(trace)
        return response
    except TimeoutError as exc:
        trace.status = "error"
        trace.error_type = "TimeoutError"
        trace_exporter.export(trace)
        raise AssistantUnavailable("The assistant timed out") from exc
    except Exception as exc:
        trace.status = "error"
        trace.error_type = type(exc).__name__
        trace_exporter.export(trace)
        raise


async def stream_guest_turn(
    *,
    settings: Settings,
    profiles: AgentProfileRegistry,
    turn_runner: TurnRunner,
    trace_exporter: TraceExporter,
    message: str,
    history: list[StoredMessage],
    page_context: PageContext | None = None,
) -> AsyncIterator[dict[str, Any]]:
    queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()

    async def _emit(event: dict[str, Any]) -> None:
        await queue.put(event)

    async def _worker() -> None:
        try:
            result = await run_guest_turn(
                settings=settings,
                profiles=profiles,
                turn_runner=turn_runner,
                trace_exporter=trace_exporter,
                message=message,
                history=history,
                page_context=page_context,
                on_event=_emit,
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
