from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.application.chat_service import AssistantUnavailable, ChatService, ConversationNotFound
from app.infrastructure.catalog_client import CatalogUnavailable
from app.core.config import Settings, get_settings
from app.domain.chat import ChatRequest, ChatResponse

router = APIRouter()
bearer = HTTPBearer(auto_error=False)


def authenticated_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    settings: Settings = Depends(get_settings),
) -> UUID:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        claims = jwt.decode(
            credentials.credentials,
            settings.JWT_SECRET.get_secret_value(),
            algorithms=["HS256"],
            options={"require": ["sub", "exp", "type"]},
        )
        if claims.get("type") != "access":
            raise ValueError("Invalid token type")
        return UUID(claims["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(status_code=401, detail="Invalid or expired token") from None


@router.post("/chat/messages", response_model=ChatResponse)
async def send_message(
    payload: ChatRequest,
    request: Request,
    user_id: UUID = Depends(authenticated_user),
):
    service: ChatService = request.app.state.chat_service
    try:
        return await service.send(user_id, payload.message, payload.conversation_id)
    except ConversationNotFound:
        raise HTTPException(status_code=404, detail="Conversation not found") from None
    except ValueError:
        raise HTTPException(status_code=502, detail="Assistant returned an invalid tool request") from None
    except CatalogUnavailable:
        raise HTTPException(status_code=503, detail="Product catalog is temporarily unavailable") from None
    except AssistantUnavailable:
        raise HTTPException(status_code=503, detail="Assistant is temporarily unavailable") from None
    except Exception as exc:
        from openai import APIConnectionError, APIStatusError, APITimeoutError

        if isinstance(exc, (APIConnectionError, APIStatusError, APITimeoutError)):
            raise HTTPException(status_code=503, detail="Assistant is temporarily unavailable") from None
        raise
