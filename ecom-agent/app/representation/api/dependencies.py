"""FastAPI authentication, rate-limiting, and service-injection dependencies."""

from __future__ import annotations

import hmac
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, Header, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.application.actions.executor import ActionExecutor
from app.application.chat_service import ChatService
from app.core.config import Settings, get_settings
from app.infrastructure.feedback_client import BackendFeedbackClient
from app.infrastructure.rate_limiter import RateLimiter, UserRateLimiter

bearer = HTTPBearer(auto_error=False)


def require_agent_api_key(
    settings: Annotated[Settings, Depends(get_settings)],
    x_agent_api_key: Annotated[str | None, Header(alias="X-Agent-API-Key")] = None,
) -> None:
    expected = settings.AGENT_API_KEY.get_secret_value().strip()
    if not expected:
        raise HTTPException(
            status_code=503,
            detail="Agent gateway authentication is not configured",
        )
    if not x_agent_api_key or not hmac.compare_digest(x_agent_api_key, expected):
        raise HTTPException(status_code=401, detail="Invalid agent API key")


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


def get_access_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> str | None:
    return credentials.credentials if credentials else None


def get_rate_limiter(request: Request, settings: Settings) -> RateLimiter:
    limiter: RateLimiter | None = getattr(request.app.state, "rate_limiter", None)
    if limiter is None:
        limiter = UserRateLimiter(settings.RATE_LIMIT_REQUESTS, settings.RATE_LIMIT_WINDOW_SECONDS)
        request.app.state.rate_limiter = limiter
    return limiter


def enforce_rate_limit(
    request: Request,
    user_id: Annotated[UUID, Depends(authenticated_user)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> UUID:
    if not get_rate_limiter(request, settings).allow(user_id):
        raise HTTPException(status_code=429, detail="Too many requests, please try again later")
    return user_id


def get_chat_service(request: Request) -> ChatService:
    return request.app.state.chat_service


def get_action_executor(request: Request) -> ActionExecutor:
    executor: ActionExecutor | None = getattr(request.app.state, "action_executor", None)
    if executor is None:
        raise HTTPException(status_code=503, detail="Action execution is not configured")
    return executor


def get_feedback_client(request: Request) -> BackendFeedbackClient:
    client: BackendFeedbackClient | None = getattr(request.app.state, "feedback_client", None)
    if client is None:
        raise HTTPException(status_code=503, detail="Feedback service is not configured")
    return client
