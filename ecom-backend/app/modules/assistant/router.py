"""API endpoints for AI assistant conversation persistence."""

import hmac
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response

from app.api.deps import DB, CurrentUser
from app.core.config import get_settings
from app.modules.assistant import feedback_service, service
from app.modules.assistant.gateway_router import ensure_mode_allowed
from app.modules.assistant.schemas import (
    AssistantConversationContext,
    AssistantConversationDetail,
    AssistantConversationSummary,
    AssistantFeedbackRead,
    AssistantFeedbackRequest,
    AssistantMode,
    AssistantTelemetryAck,
    AssistantTurnCreate,
    AssistantTurnRead,
    AssistantTurnTelemetryCreate,
)

router = APIRouter(prefix="/assistant", tags=["Assistant Conversations"])


def require_agent_api_key(
    x_agent_api_key: Annotated[str | None, Header(alias="X-Agent-API-Key")] = None,
) -> None:
    expected = get_settings().AGENT_API_KEY.get_secret_value().strip()
    if not expected:
        raise HTTPException(
            status_code=503,
            detail={"code": "agent_storage_not_configured"},
        )
    if not x_agent_api_key or not hmac.compare_digest(x_agent_api_key, expected):
        raise HTTPException(
            status_code=401,
            detail={"code": "invalid_agent_api_key"},
        )


AgentAuth = Annotated[None, Depends(require_agent_api_key)]


@router.get("/conversations", response_model=list[AssistantConversationSummary])
def list_conversations(
    db: DB,
    user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    mode: Annotated[AssistantMode, Query()] = "customer",
) -> list[AssistantConversationSummary]:
    ensure_mode_allowed(db, user.id, mode)
    return service.list_conversations(db, user.id, mode=mode, limit=limit)


@router.get("/conversations/{conversation_id}", response_model=AssistantConversationDetail)
def get_conversation(
    conversation_id: UUID,
    db: DB,
    user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    mode: Annotated[AssistantMode, Query()] = "customer",
) -> AssistantConversationDetail:
    ensure_mode_allowed(db, user.id, mode)
    return service.get_conversation_detail(
        db,
        conversation_id,
        user.id,
        mode=mode,
        limit=limit,
    )


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(
    conversation_id: UUID,
    db: DB,
    user: CurrentUser,
    mode: Annotated[AssistantMode, Query()] = "customer",
) -> Response:
    ensure_mode_allowed(db, user.id, mode)
    service.delete_conversation(db, conversation_id, user.id, mode=mode)
    return Response(status_code=204)


@router.get("/conversations/{conversation_id}/context", response_model=AssistantConversationContext)
def get_conversation_context(
    conversation_id: UUID,
    db: DB,
    user: CurrentUser,
    _: AgentAuth,
    limit: Annotated[int, Query(ge=1, le=200)] = 12,
    mode: Annotated[AssistantMode, Query()] = "customer",
) -> AssistantConversationContext:
    ensure_mode_allowed(db, user.id, mode)
    return service.get_conversation_context(
        db,
        conversation_id,
        user.id,
        mode=mode,
        limit=limit,
    )


@router.post("/conversations/{conversation_id}/turns", status_code=201, response_model=AssistantTurnRead)
def save_conversation_turn(
    conversation_id: UUID,
    payload: AssistantTurnCreate,
    db: DB,
    user: CurrentUser,
    _: AgentAuth,
) -> AssistantTurnRead:
    ensure_mode_allowed(db, user.id, payload.mode)
    return service.save_turn(db, conversation_id, user.id, payload)


@router.post("/telemetry/turns", status_code=201, response_model=AssistantTelemetryAck)
def record_turn_telemetry(
    payload: AssistantTurnTelemetryCreate,
    db: DB,
    user: CurrentUser,
    _: AgentAuth,
) -> AssistantTelemetryAck:
    ensure_mode_allowed(db, user.id, payload.mode)
    return service.record_turn_telemetry(db, user.id, payload)


@router.post("/feedback", response_model=AssistantFeedbackRead)
def submit_turn_feedback(
    payload: AssistantFeedbackRequest,
    db: DB,
    user: CurrentUser,
) -> AssistantFeedbackRead:
    return feedback_service.record_turn_feedback(db, user.id, payload)
