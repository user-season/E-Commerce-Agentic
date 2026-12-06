"""Persistence service for AI assistant conversations and messages."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import delete, desc, func, select
from sqlalchemy.orm import Session, aliased

from app.modules.assistant.models import (
    AssistantConversation,
    AssistantMessage,
    AssistantTurnMetric,
)
from app.modules.assistant.schemas import (
    AssistantConversationContext,
    AssistantConversationDetail,
    AssistantConversationSummary,
    AssistantMessageRead,
    AssistantMode,
    AssistantTelemetryAck,
    AssistantTurnCreate,
    AssistantTurnRead,
    AssistantTurnTelemetryCreate,
)

DEFAULT_CONVERSATION_TITLE = "Cuộc trò chuyện mới"


def _extract_applied_filters(state: Any) -> dict[str, Any]:
    if not isinstance(state, dict):
        return {}
    filters = state.get("filters")
    if not isinstance(filters, dict):
        return {}
    return {key: value for key, value in filters.items() if value is not None}


def _to_message_read(row: AssistantMessage) -> AssistantMessageRead:
    return AssistantMessageRead(
        role=row.role,  # type: ignore[arg-type]
        content=row.content,
        created_at=row.created_at,
    )


def _recent_messages(db: Session, conversation_id: UUID, limit: int) -> list[AssistantMessageRead]:
    rows = db.scalars(
        select(AssistantMessage)
        .where(AssistantMessage.conversation_id == conversation_id)
        .order_by(desc(AssistantMessage.id))
        .limit(limit)
    ).all()
    return [_to_message_read(row) for row in reversed(rows)]


def list_conversations(
    db: Session,
    owner_id: UUID,
    *,
    mode: AssistantMode = "customer",
    limit: int = 20,
) -> list[AssistantConversationSummary]:
    bounded_limit = max(1, min(limit, 100))

    first_msg = aliased(AssistantMessage)
    first_user_message = (
        select(first_msg.content)
        .where(
            first_msg.conversation_id == AssistantConversation.id,
            first_msg.role == "user",
        )
        .correlate(AssistantConversation)
        .order_by(first_msg.id.asc())
        .limit(1)
        .scalar_subquery()
    )
    msg_count = func.count(AssistantMessage.id).label("message_count")
    last_msg_id = func.max(AssistantMessage.id).label("last_message_id")
    last_msg_at = func.max(AssistantMessage.created_at).label("last_message_at")

    rows = db.execute(
        select(
            AssistantConversation.id,
            AssistantConversation.mode,
            AssistantConversation.created_at,
            msg_count,
            last_msg_at,
            first_user_message.label("first_user_message"),
        )
        .join(AssistantMessage, AssistantMessage.conversation_id == AssistantConversation.id)
        .where(
            AssistantConversation.owner_id == owner_id,
            AssistantConversation.mode == mode,
        )
        .group_by(
            AssistantConversation.id,
            AssistantConversation.mode,
            AssistantConversation.created_at,
        )
        .having(func.count(AssistantMessage.id) > 0)
        .order_by(desc(last_msg_id), desc(AssistantConversation.created_at))
        .limit(bounded_limit)
    ).all()

    return [
        AssistantConversationSummary(
            id=row.id,
            mode=row.mode,
            title=str(row.first_user_message or "").strip()[:80] or DEFAULT_CONVERSATION_TITLE,
            message_count=int(row.message_count),
            created_at=row.created_at,
            updated_at=row.last_message_at or row.created_at,
        )
        for row in rows
    ]


def get_conversation_detail(
    db: Session,
    conversation_id: UUID,
    owner_id: UUID,
    *,
    mode: AssistantMode = "customer",
    limit: int = 100,
) -> AssistantConversationDetail:
    bounded_limit = max(1, min(limit, 200))
    conv = db.scalar(
        select(AssistantConversation).where(
            AssistantConversation.id == conversation_id,
            AssistantConversation.owner_id == owner_id,
            AssistantConversation.mode == mode,
        )
    )
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    raw_state = conv.state if isinstance(conv.state, dict) else {}
    raw_facts = raw_state.get("pinned_facts")
    return AssistantConversationDetail(
        id=conv.id,
        mode=conv.mode,  # type: ignore[arg-type]
        messages=_recent_messages(db, conv.id, bounded_limit),
        applied_filters=_extract_applied_filters(conv.state),
        running_summary=str(raw_state.get("running_summary") or ""),
        pinned_facts=[str(item) for item in raw_facts if isinstance(item, str)][:12]
        if isinstance(raw_facts, list)
        else [],
        created_at=conv.created_at,
    )


def get_conversation_context(
    db: Session,
    conversation_id: UUID,
    owner_id: UUID,
    *,
    mode: AssistantMode = "customer",
    limit: int = 12,
) -> AssistantConversationContext:
    bounded_limit = max(1, min(limit, 200))
    conv = db.scalar(
        select(AssistantConversation).where(
            AssistantConversation.id == conversation_id,
            AssistantConversation.owner_id == owner_id,
            AssistantConversation.mode == mode,
        )
    )
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    total_messages = int(
        db.scalar(
            select(func.count(AssistantMessage.id)).where(
                AssistantMessage.conversation_id == conv.id
            )
        )
        or 0
    )
    return AssistantConversationContext(
        id=conv.id,
        mode=conv.mode,  # type: ignore[arg-type]
        messages=_recent_messages(db, conv.id, bounded_limit),
        state=conv.state if isinstance(conv.state, dict) else {},
        total_messages=total_messages,
        created_at=conv.created_at,
    )


def save_turn(
    db: Session,
    conversation_id: UUID,
    owner_id: UUID,
    payload: AssistantTurnCreate,
) -> AssistantTurnRead:
    now = datetime.now(UTC)
    stmt = select(AssistantConversation).where(AssistantConversation.id == conversation_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    conv = db.scalar(stmt)

    if conv is None:
        if payload.expect_existing:
            raise HTTPException(status_code=404, detail="Conversation not found")
        conv = AssistantConversation(
            id=conversation_id,
            owner_id=owner_id,
            mode=payload.mode,
            state=dict(payload.state),
            created_at=now,
            updated_at=now,
        )
        db.add(conv)
        db.flush()
    else:
        if conv.owner_id != owner_id or conv.mode != payload.mode:
            raise HTTPException(status_code=404, detail="Conversation not found")
        if not payload.expect_existing:
            raise HTTPException(status_code=409, detail="Conversation already exists")
        conv.state = dict(payload.state)
        conv.updated_at = now

    db.add(
        AssistantMessage(
            conversation_id=conv.id,
            role="user",
            content=payload.user_message,
            created_at=now,
        )
    )
    db.flush()
    db.add(
        AssistantMessage(
            conversation_id=conv.id,
            role="assistant",
            content=payload.assistant_message,
            created_at=now,
        )
    )
    if payload.telemetry is not None:
        _stage_turn_metric(
            db,
            owner_id=owner_id,
            conversation_id=conv.id,
            telemetry=payload.telemetry,
            mode_override=payload.mode,
            now=now,
        )
    db.commit()

    count = db.scalar(
        select(func.count(AssistantMessage.id)).where(
            AssistantMessage.conversation_id == conv.id
        )
    )
    return AssistantTurnRead(
        id=conv.id,
        mode=conv.mode,  # type: ignore[arg-type]
        message_count=int(count or 0),
        updated_at=conv.updated_at,
    )


def delete_conversation(
    db: Session,
    conversation_id: UUID,
    owner_id: UUID,
    *,
    mode: AssistantMode = "customer",
) -> None:
    conv = db.scalar(
        select(AssistantConversation).where(
            AssistantConversation.id == conversation_id,
            AssistantConversation.owner_id == owner_id,
            AssistantConversation.mode == mode,
        )
    )
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    db.execute(
        delete(AssistantMessage).where(AssistantMessage.conversation_id == conv.id)
    )
    db.delete(conv)
    db.commit()


def _stage_turn_metric(
    db: Session,
    *,
    owner_id: UUID,
    conversation_id: UUID | None,
    telemetry: AssistantTurnTelemetryCreate,
    mode_override: AssistantMode | None = None,
    now: datetime | None = None,
) -> bool:
    existing = db.scalar(
        select(AssistantTurnMetric.id).where(AssistantTurnMetric.trace_id == telemetry.trace_id)
    )
    if existing is not None:
        return False

    linked_conversation_id = conversation_id
    if linked_conversation_id is not None:
        conv_exists = db.scalar(
            select(AssistantConversation.id).where(
                AssistantConversation.id == linked_conversation_id,
                AssistantConversation.owner_id == owner_id,
            )
        )
        if conv_exists is None:
            linked_conversation_id = None

    db.add(
        AssistantTurnMetric(
            trace_id=telemetry.trace_id,
            conversation_id=linked_conversation_id,
            owner_id=owner_id,
            mode=mode_override or telemetry.mode,
            status=telemetry.status,
            error_type=telemetry.error_type,
            model=telemetry.model,
            prompt_version=telemetry.prompt_version,
            duration_ms=telemetry.duration_ms,
            tool_rounds=telemetry.tool_rounds,
            tools_used=list(telemetry.tools_used),
            tool_errors=telemetry.tool_errors,
            input_tokens=telemetry.input_tokens,
            output_tokens=telemetry.output_tokens,
            cached_tokens=telemetry.cached_tokens,
            products_returned=telemetry.products_returned,
            shops_returned=telemetry.shops_returned,
            created_at=now or datetime.now(UTC),
        )
    )
    return True


def record_turn_telemetry(
    db: Session,
    owner_id: UUID,
    payload: AssistantTurnTelemetryCreate,
) -> AssistantTelemetryAck:
    recorded = _stage_turn_metric(
        db,
        owner_id=owner_id,
        conversation_id=payload.conversation_id,
        telemetry=payload,
    )
    if recorded:
        db.commit()
    return AssistantTelemetryAck(trace_id=payload.trace_id, recorded=recorded)
