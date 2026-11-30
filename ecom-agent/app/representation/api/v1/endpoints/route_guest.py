"""Unauthenticated guest chat endpoints (public catalog & policies, IP rate-limited)."""

from __future__ import annotations

import json
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.application.chat_service import ChatService
from app.core.errors import map_service_error
from app.domain.chat import ChatResponse, GuestChatRequest
from app.representation.api.dependencies import (
    enforce_guest_rate_limit,
    get_chat_service,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/chat/guest/messages", response_model=ChatResponse)
async def send_guest_message(
    payload: GuestChatRequest,
    _client_ip: Annotated[str, Depends(enforce_guest_rate_limit)],
    service: Annotated[ChatService, Depends(get_chat_service)],
):
    try:
        return await service.send_guest(
            payload.message,
            history=payload.history,
            page_context=payload.page_context,
        )
    except Exception as exc:
        mapped = map_service_error(exc)
        if mapped is None:
            raise
        status_code, detail = mapped
        if status_code >= 500:
            logger.warning("Guest chat failed (%d): %s", status_code, type(exc).__name__)
        raise HTTPException(status_code=status_code, detail=detail) from None


@router.post("/chat/guest/messages/stream")
async def send_guest_message_stream(
    payload: GuestChatRequest,
    _client_ip: Annotated[str, Depends(enforce_guest_rate_limit)],
    service: Annotated[ChatService, Depends(get_chat_service)],
):
    async def _event_generator():
        async for item in service.send_guest_stream(
            payload.message,
            history=payload.history,
            page_context=payload.page_context,
        ):
            event_name = item["event"]
            data_json = json.dumps(item["data"], ensure_ascii=False)
            yield f"event: {event_name}\ndata: {data_json}\n\n"

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
