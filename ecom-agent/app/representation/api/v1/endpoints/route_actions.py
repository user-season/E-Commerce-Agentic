"""HITL confirmed-action execution and user turn feedback endpoints."""

from __future__ import annotations

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from app.application.actions.executor import ActionExecutor
from app.domain.actions import (
    ActionExecuteRequest,
    ActionExecuteResponse,
    TurnFeedbackRequest,
    TurnFeedbackResponse,
)
from app.infrastructure.feedback_client import BackendFeedbackClient
from app.representation.api.dependencies import (
    authenticated_user,
    enforce_rate_limit,
    get_access_token,
    get_action_executor,
    get_feedback_client,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/chat/actions/execute", response_model=ActionExecuteResponse)
async def execute_chat_action(
    payload: ActionExecuteRequest,
    _user_id: Annotated[UUID, Depends(enforce_rate_limit)],
    access_token: Annotated[str | None, Depends(get_access_token)],
    executor: Annotated[ActionExecutor, Depends(get_action_executor)],
):
    if not access_token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return await executor.execute(request=payload, access_token=access_token)


@router.post("/chat/feedback", response_model=TurnFeedbackResponse)
async def submit_turn_feedback(
    payload: TurnFeedbackRequest,
    _user_id: Annotated[UUID, Depends(authenticated_user)],
    access_token: Annotated[str | None, Depends(get_access_token)],
    feedback_client: Annotated[BackendFeedbackClient, Depends(get_feedback_client)],
):
    if not access_token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        return await feedback_client.submit(access_token=access_token, payload=payload)
    except Exception as exc:
        logger.warning("Turn feedback submission failed: %s", exc)
        raise HTTPException(status_code=502, detail="Could not save feedback right now") from None
