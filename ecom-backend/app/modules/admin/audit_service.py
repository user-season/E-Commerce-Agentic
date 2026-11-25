"""Filtered pagination and CSV export service for Admin Audit Logs."""

import csv
import io
import json
from datetime import UTC, datetime
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.modules.admin.ai_analytics_schemas import AuditLogItemRead, AuditLogPage
from app.modules.admin.models import AuditLog
from app.modules.admin.service import audit
from app.modules.users.user_models import User

MAX_AUDIT_EXPORT_ROWS = 5_000


def _utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _safe_csv_text(value: str) -> str:
    if value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{value}"
    return value


def _build_audit_filters(
    *,
    action: str | None = None,
    entity_type: str | None = None,
    actor_search: str | None = None,
    entity_id: UUID | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> list:
    filters = []
    if action and action.strip():
        cleaned = action.strip()
        if cleaned.endswith("."):
            filters.append(AuditLog.action.like(f"{cleaned}%"))
        else:
            filters.append(AuditLog.action == cleaned)
    if entity_type and entity_type.strip():
        filters.append(AuditLog.entity_type == entity_type.strip())
    if entity_id is not None:
        filters.append(AuditLog.entity_id == entity_id)
    if actor_search and actor_search.strip():
        needle = actor_search.strip()
        clauses = [
            User.email.ilike(f"%{needle}%"),
            User.full_name.ilike(f"%{needle}%"),
        ]
        try:
            parsed_uuid = UUID(needle)
        except ValueError:
            parsed_uuid = None
        if parsed_uuid is not None:
            clauses.append(AuditLog.actor_id == parsed_uuid)
            clauses.append(AuditLog.entity_id == parsed_uuid)
        filters.append(or_(*clauses))
    if date_from is not None:
        filters.append(AuditLog.created_at >= _utc(date_from))
    if date_to is not None:
        filters.append(AuditLog.created_at <= _utc(date_to))
    return filters


def list_audit_logs(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 30,
    action: str | None = None,
    entity_type: str | None = None,
    actor_search: str | None = None,
    entity_id: UUID | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> AuditLogPage:
    if page < 1 or not 1 <= page_size <= 100:
        raise HTTPException(status_code=422, detail="Invalid pagination")

    filters = _build_audit_filters(
        action=action,
        entity_type=entity_type,
        actor_search=actor_search,
        entity_id=entity_id,
        date_from=date_from,
        date_to=date_to,
    )

    count_stmt = select(func.count(AuditLog.id)).outerjoin(User, User.id == AuditLog.actor_id)
    if filters:
        count_stmt = count_stmt.where(*filters)
    total = int(db.scalar(count_stmt) or 0)

    query_stmt = (
        select(AuditLog, User.email, User.full_name)
        .outerjoin(User, User.id == AuditLog.actor_id)
        .where(*filters)
        .order_by(desc(AuditLog.created_at), desc(AuditLog.id))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = db.execute(query_stmt).all()

    available_actions = [
        item
        for item in db.scalars(
            select(AuditLog.action).distinct().order_by(AuditLog.action.asc())
        ).all()
        if item
    ]
    available_entities = [
        item
        for item in db.scalars(
            select(AuditLog.entity_type).distinct().order_by(AuditLog.entity_type.asc())
        ).all()
        if item
    ]

    return AuditLogPage(
        items=[
            AuditLogItemRead(
                id=log.id,
                actor_id=log.actor_id,
                actor_email=actor_email,
                actor_name=actor_name,
                action=log.action,
                entity_type=log.entity_type,
                entity_id=log.entity_id,
                detail=log.detail if isinstance(log.detail, dict) else {},
                created_at=log.created_at,
            )
            for log, actor_email, actor_name in rows
        ],
        page=page,
        page_size=page_size,
        total=total,
        available_actions=available_actions,
        available_entity_types=available_entities,
    )


def export_audit_logs_csv(
    db: Session,
    admin: User,
    *,
    action: str | None = None,
    entity_type: str | None = None,
    actor_search: str | None = None,
    entity_id: UUID | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> str:
    filters = _build_audit_filters(
        action=action,
        entity_type=entity_type,
        actor_search=actor_search,
        entity_id=entity_id,
        date_from=date_from,
        date_to=date_to,
    )
    rows = db.execute(
        select(AuditLog, User.email, User.full_name)
        .outerjoin(User, User.id == AuditLog.actor_id)
        .where(*filters)
        .order_by(desc(AuditLog.created_at), desc(AuditLog.id))
        .limit(MAX_AUDIT_EXPORT_ROWS)
    ).all()

    buf = io.StringIO()
    # UTF-8 BOM for proper Vietnamese rendering in Excel
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow([
        "id",
        "created_at",
        "actor_id",
        "actor_email",
        "actor_name",
        "action",
        "entity_type",
        "entity_id",
        "detail",
    ])
    for log, actor_email, actor_name in rows:
        writer.writerow([
            str(log.id),
            _utc(log.created_at).isoformat(),
            str(log.actor_id),
            _safe_csv_text(actor_email or ""),
            _safe_csv_text(actor_name or ""),
            log.action,
            log.entity_type,
            str(log.entity_id),
            _safe_csv_text(json.dumps(log.detail or {}, ensure_ascii=False)),
        ])

    audit(
        db,
        admin,
        "audit.exported",
        "audit_log",
        admin.id,
        {
            "exported_rows": len(rows),
            "filters": {
                "action": action,
                "entity_type": entity_type,
                "actor_search": actor_search,
                "entity_id": str(entity_id) if entity_id else None,
                "date_from": date_from.isoformat() if date_from else None,
                "date_to": date_to.isoformat() if date_to else None,
            },
        },
    )
    db.commit()
    return buf.getvalue()
