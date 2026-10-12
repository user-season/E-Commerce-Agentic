from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from auth import require_ops_user
from services.gemini_service import (
    generate_agent_answer,
    get_agent_backend_name,
)


router = APIRouter(
    prefix="/agent",
    tags=["agent"],
)


class ChatMessage(BaseModel):
    role: str
    text: str


class AgentChatRequest(BaseModel):
    question: str = Field(
        min_length=1,
        max_length=5000,
    )

    lookback_days: int = Field(
        gt=0,
        le=3650,
    )

    data: dict[str, Any] = Field(
        default_factory=dict
    )

    history: list[ChatMessage] = Field(
        default_factory=list
    )


class AgentChatResponse(BaseModel):
    answer: str
    model: str
    lookback_days: int


@router.post(
    "/chat",
    response_model=AgentChatResponse,
)
async def chat_with_agent(
    request: AgentChatRequest,
    _user: dict = Depends(require_ops_user),
):
    try:
        history = [
            {
                "role": item.role,
                "text": item.text,
            }
            for item in request.history
        ]

        answer = await run_in_threadpool(
            generate_agent_answer,
            question=request.question,
            lookback_days=request.lookback_days,
            data=request.data,
            history=history,
        )

        return AgentChatResponse(
            answer=answer,
            model=get_agent_backend_name(),
            lookback_days=request.lookback_days,
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Gemini Agent failed: {exc}",
        )
