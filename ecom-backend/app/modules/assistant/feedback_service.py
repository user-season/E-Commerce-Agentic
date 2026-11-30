"""User feedback persistence for AI assistant turns."""

from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.assistant.models import AssistantTurnMetric
from app.modules.assistant.schemas import (
    AssistantFeedbackRead,
    AssistantFeedbackRequest,
)


def record_turn_feedback(
    db: Session,
    owner_id: UUID,
    payload: AssistantFeedbackRequest,
) -> AssistantFeedbackRead:
    metric = db.scalar(
        select(AssistantTurnMetric).where(
            AssistantTurnMetric.trace_id == payload.trace_id,
            AssistantTurnMetric.owner_id == owner_id,
        )
    )
    if metric is None:
        raise HTTPException(status_code=404, detail="Assistant turn not found")

    metric.user_feedback = payload.rating
    metric.feedback_note = payload.note.strip()[:500] if payload.note else None
    db.commit()
    return AssistantFeedbackRead(
        trace_id=metric.trace_id,
        rating=payload.rating,
        note=metric.feedback_note,
    )
