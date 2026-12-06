"""Execution of validated assistant tool-call batches."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from app.application.tool_registry import ToolContext, ToolDispatchResult, ToolRegistry
from app.infrastructure.telemetry import TurnTrace

logger = logging.getLogger(__name__)
EventCallback = Callable[[dict[str, Any]], Awaitable[None]]


def _log_tool_result(result: ToolDispatchResult) -> None:
    if result.had_error:
        logger.info(
            "Tool %s failed (%s, %.0fms)",
            result.tool_name,
            result.error_code or "error",
            result.duration_ms,
        )
    else:
        logger.info("Tool %s succeeded (%.0fms)", result.tool_name, result.duration_ms)


def _record_dispatch_outcome(
    call: Any,
    dispatch_result: ToolDispatchResult,
    trace: TurnTrace,
    *,
    started_offset_ms: float,
    parallel: bool,
) -> dict[str, Any]:
    _log_tool_result(dispatch_result)
    status = "error" if dispatch_result.had_error else "ok"
    trace.record_span(
        name=f"tool.{call.name}",
        kind="tool",
        started_offset_ms=started_offset_ms,
        duration_ms=dispatch_result.duration_ms,
        status=status,
        attributes={
            "parallel": parallel,
            **({"error_code": dispatch_result.error_code} if dispatch_result.error_code else {}),
        },
    )
    trace.record_tool_payload(
        name=call.name,
        raw_arguments=call.arguments,
        output=dispatch_result.output,
        status=status,
        duration_ms=dispatch_result.duration_ms,
        error_code=dispatch_result.error_code,
    )
    return {
        "type": "function_call_output",
        "call_id": call.call_id,
        "output": dispatch_result.output,
    }


async def run_tool_batch(
    calls: list[Any],
    ctx: ToolContext,
    trace: TurnTrace,
    *,
    registry: ToolRegistry,
    on_event: EventCallback | None = None,
) -> tuple[list[dict[str, Any]], list[str], int]:
    outputs: list[dict[str, Any]] = []
    tools_used: list[str] = []
    error_count = 0

    can_parallelize = (
        len(calls) > 1
        and all(registry.is_parallel_safe(call.name) for call in calls)
    )

    if can_parallelize:
        if on_event is not None:
            primary = calls[0].name
            await on_event({
                "event": "status",
                "data": {
                    "stage": "tool",
                    "tool": primary,
                    "tools": [call.name for call in calls],
                    "message": registry.status_message(primary),
                },
            })

        batch_offset = trace.offset_ms()
        initial_state = ctx.state

        async def _run_one(call: Any) -> tuple[ToolContext, ToolDispatchResult]:
            local_ctx = ctx.fork_for_parallel()
            result = await registry.dispatch(call.name, call.arguments, local_ctx)
            return local_ctx, result

        results = await asyncio.gather(*(_run_one(call) for call in calls))
        for call, (local_ctx, dispatch_result) in zip(calls, results):
            ctx.products.update(local_ctx.products)
            ctx.shops.update(local_ctx.shops)
            ctx.state = ctx.state.merge_from(initial_state, local_ctx.state)
            if local_ctx.pending_action is not None:
                ctx.pending_action = local_ctx.pending_action
            outputs.append(
                _record_dispatch_outcome(
                    call,
                    dispatch_result,
                    trace,
                    started_offset_ms=batch_offset,
                    parallel=True,
                )
            )
            tools_used.append(call.name)
            if dispatch_result.had_error:
                error_count += 1
        return outputs, tools_used, error_count

    for call in calls:
        if on_event is not None:
            await on_event({
                "event": "status",
                "data": {
                    "stage": "tool",
                    "tool": call.name,
                    "message": registry.status_message(call.name),
                },
            })
        started_offset = trace.offset_ms()
        dispatch_result = await registry.dispatch(call.name, call.arguments, ctx)
        outputs.append(
            _record_dispatch_outcome(
                call,
                dispatch_result,
                trace,
                started_offset_ms=started_offset,
                parallel=False,
            )
        )
        tools_used.append(call.name)
        if dispatch_result.had_error:
            error_count += 1
    return outputs, tools_used, error_count
