import logging
import time
from collections import defaultdict, deque
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from openai import APIConnectionError, APIStatusError, APITimeoutError

from app.application.chat_service import AssistantUnavailable, ChatService, ConversationNotFound
from app.core.config import Settings, get_settings
from app.domain.chat import ChatRequest, ChatResponse
from app.infrastructure.catalog_client import CatalogUnavailable

logger = logging.getLogger(__name__)
router = APIRouter()
bearer = HTTPBearer(auto_error=False)


class UserRateLimiter:
    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[UUID, deque[float]] = defaultdict(deque)

    def allow(self, user_id: UUID) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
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
    except (AssistantUnavailable, APIConnectionError, APIStatusError, APITimeoutError) as exc:
        logger.warning("Assistant unavailable: %s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Assistant is temporarily unavailable") from None
