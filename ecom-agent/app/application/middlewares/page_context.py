"""Middleware injecting active storefront/dashboard route context into the turn."""

from __future__ import annotations

import json
from typing import Any

from app.domain.chat import ChatMode, ChatResponse, ConversationState, PageContext
from app.infrastructure.telemetry import TurnTrace


def format_page_context_message(page_context: PageContext) -> dict[str, Any]:
    payload: dict[str, Any] = {"pathname": page_context.pathname}
    if page_context.product_id is not None:
        payload["active_product_id"] = str(page_context.product_id)
    if page_context.shop_id is not None:
        payload["active_shop_id"] = str(page_context.shop_id)
    if page_context.order_id is not None:
        payload["active_order_id"] = str(page_context.order_id)
    return {
        "role": "system",
        "content": (
            "Current page context (user is actively viewing this screen; resolve 'sản phẩm này', "
            "'shop này', or 'đơn này' using these IDs when relevant): "
            f"{json.dumps(payload, ensure_ascii=False)}"
        ),
    }


class PageContextMiddleware:
    """Appends structured UI page context when supplied on the turn."""

    async def before_turn(
        self,
        *,
        mode: ChatMode,
        message: str,
        state: ConversationState,
        input_items: list[dict[str, Any]],
        page_context: PageContext | None = None,
    ) -> list[dict[str, Any]]:
        if page_context is None:
            return input_items
        return [*input_items, format_page_context_message(page_context)]

    async def after_response(
        self,
        *,
        mode: ChatMode,
        response: ChatResponse,
        trace: TurnTrace,
    ) -> ChatResponse:
        return response
