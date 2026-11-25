import json
import logging
import time
from collections import defaultdict, deque
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from openai import APIConnectionError, APIStatusError, APITimeoutError

from app.application.chat_service import AssistantUnavailable, ChatService, ConversationNotFound
from app.core.config import Settings, get_settings
from app.domain.chat import (
    ChatMode,
    ChatRequest,
    ChatResponse,
    ConversationDetail,
    ConversationSummary,
)
from app.infrastructure.catalog_client import CatalogUnavailable
from app.infrastructure.conversation_store import ConversationStoreUnavailable

logger = logging.getLogger(__name__)
router = APIRouter()
bearer = HTTPBearer(auto_error=False)


class UserRateLimiter:
    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[UUID, deque[float]] = defaultdict(deque)
        self._ops = 0

    def _prune_stale_users(self, cutoff: float) -> None:
        empty_keys = [
            uid for uid, bucket in self._hits.items()
            if not bucket or bucket[-1] <= cutoff
        ]
        for uid in empty_keys:
            self._hits.pop(uid, None)

    def allow(self, user_id: UUID) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        self._ops += 1
        if self._ops % 256 == 0:
            self._prune_stale_users(cutoff)
        bucket = self._hits[user_id]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(now)
        return True


def authenticated_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> UUID:
    secret = settings.JWT_SECRET.get_secret_value().strip()
    if not secret:
        raise HTTPException(status_code=503, detail="Authentication is not configured")
    if credentials is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        claims = jwt.decode(
            credentials.credentials,
            secret,
            algorithms=["HS256"],
            options={"require": ["sub", "exp", "type"]},
        )
        if claims.get("type") != "access":
            raise ValueError("Invalid token type")
        return UUID(claims["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(status_code=401, detail="Invalid or expired token") from None


def _get_rate_limiter(request: Request, settings: Settings) -> UserRateLimiter:
    limiter: UserRateLimiter | None = getattr(request.app.state, "rate_limiter", None)
    if limiter is None:
        limiter = UserRateLimiter(settings.RATE_LIMIT_REQUESTS, settings.RATE_LIMIT_WINDOW_SECONDS)
        request.app.state.rate_limiter = limiter
    return limiter


@router.post("/chat/messages", response_model=ChatResponse)
async def send_message(
    payload: ChatRequest,
    request: Request,
    user_id: Annotated[UUID, Depends(authenticated_user)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    if not _get_rate_limiter(request, settings).allow(user_id):
        raise HTTPException(status_code=429, detail="Too many requests, please try again later")
    service: ChatService = request.app.state.chat_service
    try:
        return await service.send(
            user_id,
            payload.message,
            payload.conversation_id,
            mode=payload.mode,
            access_token=credentials.credentials if credentials else None,
        )
    except ConversationNotFound:
        raise HTTPException(status_code=404, detail="Conversation not found") from None
    except (ValueError, TypeError) as exc:
        logger.warning("Invalid assistant tool request: %s", exc)
        raise HTTPException(status_code=502, detail="Assistant returned an invalid tool request") from None
    except CatalogUnavailable as exc:
        logger.warning("Catalog unavailable: %s", exc)
        raise HTTPException(status_code=503, detail="Product catalog is temporarily unavailable") from None
    except ConversationStoreUnavailable as exc:
        logger.warning("Conversation storage unavailable: %s", exc)
        raise HTTPException(
            status_code=503, detail="Conversation storage is temporarily unavailable"
        ) from None
    except (AssistantUnavailable, APIConnectionError, APIStatusError, APITimeoutError) as exc:
        logger.warning("Assistant unavailable: %s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Assistant is temporarily unavailable") from None


@router.post("/chat/messages/stream")
async def send_message_stream(
    payload: ChatRequest,
    request: Request,
    user_id: Annotated[UUID, Depends(authenticated_user)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    if not _get_rate_limiter(request, settings).allow(user_id):
        raise HTTPException(status_code=429, detail="Too many requests, please try again later")
    service: ChatService = request.app.state.chat_service
    token = credentials.credentials if credentials else None

    async def _event_generator():
        async for item in service.send_stream(
            user_id,
            payload.message,
            payload.conversation_id,
            mode=payload.mode,
            access_token=token,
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
    request: Request,
    user_id: Annotated[UUID, Depends(authenticated_user)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    mode: Annotated[ChatMode, Query()] = "customer",
):
    service: ChatService = request.app.state.chat_service
    try:
        return await service.list_conversations(
            user_id,
            limit=limit,
            mode=mode,
            access_token=credentials.credentials if credentials else None,
        )
    except ConversationStoreUnavailable as exc:
        logger.warning("Conversation storage unavailable: %s", exc)
        raise HTTPException(
            status_code=503, detail="Conversation storage is temporarily unavailable"
        ) from None


@router.get("/chat/conversations/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: UUID,
    request: Request,
    user_id: Annotated[UUID, Depends(authenticated_user)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    mode: Annotated[ChatMode, Query()] = "customer",
):
    service: ChatService = request.app.state.chat_service
    try:
        detail = await service.get_conversation(
            conversation_id,
            user_id,
            message_limit=limit,
            mode=mode,
            access_token=credentials.credentials if credentials else None,
        )
    except ConversationStoreUnavailable as exc:
        logger.warning("Conversation storage unavailable: %s", exc)
        raise HTTPException(
            status_code=503, detail="Conversation storage is temporarily unavailable"
        ) from None
    if detail is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return detail


@router.delete("/chat/conversations/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: UUID,
    request: Request,
    user_id: Annotated[UUID, Depends(authenticated_user)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    mode: Annotated[ChatMode, Query()] = "customer",
):
    service: ChatService = request.app.state.chat_service
    try:
        deleted = await service.delete_conversation(
            conversation_id,
            user_id,
            mode=mode,
            access_token=credentials.credentials if credentials else None,
        )
    except ConversationStoreUnavailable as exc:
        logger.warning("Conversation storage unavailable: %s", exc)
        raise HTTPException(
            status_code=503, detail="Conversation storage is temporarily unavailable"
        ) from None
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return Response(status_code=204)
