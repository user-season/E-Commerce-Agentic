"""Paginated AI turn query helpers for Admin AI Analytics."""

from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.modules.admin.ai_analytics_schemas import (
    AdminAiTurnPage,
    AdminAiTurnRead,
    AiModeFilter,
    AiStatusFilter,
)
from app.modules.assistant.models import AssistantTurnMetric


def utc_dt(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def list_ai_turns(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 30,
    mode: AiModeFilter = "all",
    status: AiStatusFilter = "all",
    error_type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> AdminAiTurnPage:
    if page < 1 or not 1 <= page_size <= 100:
        raise HTTPException(status_code=422, detail="Invalid pagination")

    filters = []
    if mode != "all":
        filters.append(AssistantTurnMetric.mode == mode)
    if status != "all":
        filters.append(AssistantTurnMetric.status == status)
    if error_type and error_type.strip():
        filters.append(AssistantTurnMetric.error_type == error_type.strip())
    if date_from is not None:
        filters.append(AssistantTurnMetric.created_at >= utc_dt(date_from))
    if date_to is not None:
        filters.append(AssistantTurnMetric.created_at <= utc_dt(date_to))

    total = int(
        db.scalar(select(func.count(AssistantTurnMetric.id)).where(*filters)) or 0
    )
    rows = db.scalars(
        select(AssistantTurnMetric)
        .where(*filters)
        .order_by(desc(AssistantTurnMetric.created_at), desc(AssistantTurnMetric.id))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    available_errors = [
        err
        for err in db.scalars(
            select(AssistantTurnMetric.error_type)
            .where(AssistantTurnMetric.error_type.is_not(None))
            .distinct()
            .order_by(AssistantTurnMetric.error_type.asc())
        ).all()
        if err
    ]

    return AdminAiTurnPage(
        items=[
            AdminAiTurnRead(
                id=row.id,
                trace_id=row.trace_id,
                mode=row.mode,  # type: ignore[arg-type]
                status=row.status,  # type: ignore[arg-type]
                error_type=row.error_type,
                model=row.model,
                prompt_version=row.prompt_version,
                duration_ms=row.duration_ms,
                tool_rounds=row.tool_rounds,
                tools_used=list(row.tools_used or []),
                tool_errors=row.tool_errors,
                input_tokens=row.input_tokens,
                output_tokens=row.output_tokens,
                cached_tokens=row.cached_tokens,
                products_returned=row.products_returned,
                shops_returned=row.shops_returned,
                user_feedback=row.user_feedback,  # type: ignore[arg-type]
                created_at=row.created_at,
            )
            for row in rows
        ],
        page=page,
        page_size=page_size,
        total=total,
        available_error_types=available_errors,
    )
