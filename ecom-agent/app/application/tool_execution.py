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
            _log_tool_result(dispatch_result)
            ctx.products.update(local_ctx.products)
            ctx.shops.update(local_ctx.shops)
            updates: dict[str, Any] = {}
            if local_ctx.state.selected_product_id != initial_state.selected_product_id:
                updates["selected_product_id"] = local_ctx.state.selected_product_id
                updates["selected_variant_id"] = local_ctx.state.selected_variant_id
            if local_ctx.state.recent_products != initial_state.recent_products:
                updates["recent_products"] = local_ctx.state.recent_products
                updates["result_ids"] = local_ctx.state.result_ids
            if local_ctx.state.recent_shops != initial_state.recent_shops:
                updates["recent_shops"] = local_ctx.state.recent_shops
            if local_ctx.state.active_shop_id != initial_state.active_shop_id:
                updates["active_shop_id"] = local_ctx.state.active_shop_id
            if local_ctx.state.recent_seller_products != initial_state.recent_seller_products:
                updates["recent_seller_products"] = local_ctx.state.recent_seller_products
            if local_ctx.state.recent_seller_orders != initial_state.recent_seller_orders:
                updates["recent_seller_orders"] = local_ctx.state.recent_seller_orders
            if updates:
                ctx.state = ctx.state.model_copy(update=updates)

            trace.record_span(
                name=f"tool.{call.name}",
                kind="tool",
                started_offset_ms=batch_offset,
                duration_ms=dispatch_result.duration_ms,
                status="error" if dispatch_result.had_error else "ok",
                attributes={
                    "parallel": True,
                    **({"error_code": dispatch_result.error_code} if dispatch_result.error_code else {}),
                },
            )
            trace.record_tool_payload(
                name=call.name,
                raw_arguments=call.arguments,
                output=dispatch_result.output,
                status="error" if dispatch_result.had_error else "ok",
                duration_ms=dispatch_result.duration_ms,
                error_code=dispatch_result.error_code,
            )
            tools_used.append(call.name)
            if dispatch_result.had_error:
                error_count += 1
            outputs.append({
                "type": "function_call_output",
                "call_id": call.call_id,
                "output": dispatch_result.output,
            })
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
        _log_tool_result(dispatch_result)
        trace.record_span(
            name=f"tool.{call.name}",
            kind="tool",
            started_offset_ms=started_offset,
            duration_ms=dispatch_result.duration_ms,
            status="error" if dispatch_result.had_error else "ok",
            attributes={
                "parallel": False,
                **({"error_code": dispatch_result.error_code} if dispatch_result.error_code else {}),
            },
        )
        trace.record_tool_payload(
            name=call.name,
            raw_arguments=call.arguments,
            output=dispatch_result.output,
            status="error" if dispatch_result.had_error else "ok",
            duration_ms=dispatch_result.duration_ms,
            error_code=dispatch_result.error_code,
        )
        tools_used.append(call.name)
        if dispatch_result.had_error:
            error_count += 1
        outputs.append({
            "type": "function_call_output",
            "call_id": call.call_id,
            "output": dispatch_result.output,
        })
    return outputs, tools_used, error_count
