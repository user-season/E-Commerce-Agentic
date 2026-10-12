from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from services.gemini_service import generate_commerce_agent_answer, get_agent_backend_name


router = APIRouter(prefix="/agent/commerce", tags=["commerce-agent"])


class CommerceAgentRequest(BaseModel):
    role: Literal["customer", "seller"]
    question: str = Field(min_length=1, max_length=2000)
    context: dict[str, Any] = Field(default_factory=dict)


@router.post("/chat")
async def commerce_chat(request: CommerceAgentRequest):
    try:
        answer = await run_in_threadpool(
            generate_commerce_agent_answer,
            role=request.role,
            question=request.question,
            context=request.context,
        )
        return {"answer": answer, "model": get_agent_backend_name()}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Commerce agent failed: {exc}") from exc
