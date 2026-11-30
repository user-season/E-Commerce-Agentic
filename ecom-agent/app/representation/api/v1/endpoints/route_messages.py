"""HTTP and SSE endpoints for customer and seller chat conversations."""

from __future__ import annotations

import json
import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse

from app.application.chat_service import ChatService
from app.core.errors import map_service_error
from app.domain.chat import (
    ChatMode,
    ChatRequest,
    ChatResponse,
    ConversationDetail,
    ConversationSummary,
)
from app.infrastructure.conversation_store import ConversationStoreUnavailable
from app.infrastructure.rate_limiter import UserRateLimiter
from app.representation.api.dependencies import (
    authenticated_user,
    enforce_rate_limit,
    get_access_token,
    get_chat_service,
)

logger = logging.getLogger(__name__)
router = APIRouter()

__all__ = ["UserRateLimiter", "authenticated_user", "router"]


def _raise_for_store_unavailable(exc: ConversationStoreUnavailable) -> None:
    logger.warning("Conversation storage unavailable: %s", exc)
    raise HTTPException(
        status_code=503,
        detail="Conversation storage is temporarily unavailable",
    ) from None


@router.post("/chat/messages", response_model=ChatResponse)
async def send_message(
    payload: ChatRequest,
    user_id: Annotated[UUID, Depends(enforce_rate_limit)],
    access_token: Annotated[str | None, Depends(get_access_token)],
    service: Annotated[ChatService, Depends(get_chat_service)],
):
    try:
        return await service.send(
            user_id,
            payload.message,
            payload.conversation_id,
            mode=payload.mode,
            access_token=access_token,
            page_context=payload.page_context,
        )
    except Exception as exc:
        mapped = map_service_error(exc)
        if mapped is None:
            raise
        status_code, detail = mapped
        if status_code >= 500:
            logger.warning(
                "Chat message failed (%d): %s",
                status_code,
                type(exc).__name__,
                exc_info=exc if status_code == 502 else None,
            )
        raise HTTPException(status_code=status_code, detail=detail) from None


@router.post("/chat/messages/stream")
async def send_message_stream(
    payload: ChatRequest,
    user_id: Annotated[UUID, Depends(enforce_rate_limit)],
    access_token: Annotated[str | None, Depends(get_access_token)],
    service: Annotated[ChatService, Depends(get_chat_service)],
):
    async def _event_generator():
        async for item in service.send_stream(
            user_id,
            payload.message,
            payload.conversation_id,
            mode=payload.mode,
            access_token=access_token,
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


@router.get("/chat/conversations", response_model=list[ConversationSummary])
async def list_conversations(
    user_id: Annotated[UUID, Depends(authenticated_user)],
    access_token: Annotated[str | None, Depends(get_access_token)],
    service: Annotated[ChatService, Depends(get_chat_service)],
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    mode: Annotated[ChatMode, Query()] = "customer",
):
    try:
        return await service.list_conversations(
            user_id,
            limit=limit,
            mode=mode,
            access_token=access_token,
        )
    except ConversationStoreUnavailable as exc:
        _raise_for_store_unavailable(exc)


@router.get("/chat/conversations/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: UUID,
    user_id: Annotated[UUID, Depends(authenticated_user)],
    access_token: Annotated[str | None, Depends(get_access_token)],
    service: Annotated[ChatService, Depends(get_chat_service)],
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    mode: Annotated[ChatMode, Query()] = "customer",
):
    try:
        detail = await service.get_conversation(
            conversation_id,
            user_id,
            message_limit=limit,
            mode=mode,
            access_token=access_token,
        )
        if detail is None:
            raise HTTPException(status_code=404, detail="Conversation not found")
        return detail
    except ConversationStoreUnavailable as exc:
        _raise_for_store_unavailable(exc)


@router.delete("/chat/conversations/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: UUID,
    user_id: Annotated[UUID, Depends(authenticated_user)],
    access_token: Annotated[str | None, Depends(get_access_token)],
    service: Annotated[ChatService, Depends(get_chat_service)],
    mode: Annotated[ChatMode, Query()] = "customer",
):
    try:
        deleted = await service.delete_conversation(
            conversation_id,
            user_id,
            mode=mode,
            access_token=access_token,
        )
        if not deleted:
            raise HTTPException(status_code=404, detail="Conversation not found")
    except ConversationStoreUnavailable as exc:
        _raise_for_store_unavailable(exc)
    return Response(status_code=204)
