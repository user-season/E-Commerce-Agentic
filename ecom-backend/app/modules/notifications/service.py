from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import not_found
from app.modules.notifications.models import UserNotification
from app.modules.notifications.schemas import (
    MarkAllReadResponse,
    NotificationPage,
    NotificationRead,
)
from app.modules.users.user_models import User


def notify_user(
    db: Session,
    *,
    user_id: UUID,
    title: str,
    body: str,
    category: str = "system",
    link_url: str | None = None,
) -> UserNotification:
    """Queue a durable user notification within the caller's transaction."""
    record = UserNotification(
        user_id=user_id,
        category=category[:40],
        title=title.strip()[:200],
        body=body.strip(),
        link_url=link_url[:500] if link_url else None,
        is_read=False,
        read_at=None,
    )
    db.add(record)
    return record


def unread_notification_count(db: Session, user_id: UUID) -> int:
    return (
        db.scalar(
            select(func.count(UserNotification.id)).where(
                UserNotification.user_id == user_id,
                UserNotification.is_read.is_(False),
            )
        )
        or 0
    )


def list_notifications(
    db: Session,
    user: User,
    *,
    page: int = 1,
    page_size: int = 20,
    unread_only: bool = False,
    category: str | None = None,
) -> NotificationPage:
    conditions = [UserNotification.user_id == user.id]
    if unread_only:
        conditions.append(UserNotification.is_read.is_(False))
    if category and category.strip():
        conditions.append(UserNotification.category == category.strip())

    base_stmt = select(UserNotification).where(*conditions)
    total = db.scalar(select(func.count()).select_from(base_stmt.subquery())) or 0
    unread_count = unread_notification_count(db, user.id)
    items = db.scalars(
        base_stmt.order_by(UserNotification.created_at.desc(), UserNotification.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return NotificationPage(
        items=[NotificationRead.model_validate(item) for item in items],
        unread_count=int(unread_count),
        page=page,
        page_size=page_size,
        total=int(total),
        total_pages=(int(total) + page_size - 1) // page_size,
    )


def set_notification_read(
    db: Session,
    user: User,
    notification_id: UUID,
    *,
    is_read: bool,
) -> NotificationRead:
    record = db.scalar(
        select(UserNotification).where(
            UserNotification.id == notification_id,
            UserNotification.user_id == user.id,
        )
    )
    if record is None:
        raise not_found("Notification")
    record.is_read = is_read
    record.read_at = datetime.now(timezone.utc) if is_read else None
    db.commit()
    db.refresh(record)
    return NotificationRead.model_validate(record)


def mark_all_notifications_read(db: Session, user: User) -> MarkAllReadResponse:
    now = datetime.now(timezone.utc)
    result = db.execute(
        update(UserNotification)
        .where(
            UserNotification.user_id == user.id,
            UserNotification.is_read.is_(False),
        )
        .values(is_read=True, read_at=now, updated_at=now)
    )
    db.commit()
    return MarkAllReadResponse(
        updated_count=int(result.rowcount or 0),
        unread_count=0,
    )


def delete_notification(db: Session, user: User, notification_id: UUID) -> None:
    record = db.scalar(
        select(UserNotification).where(
            UserNotification.id == notification_id,
            UserNotification.user_id == user.id,
        )
    )
    if record is None:
        raise not_found("Notification")
    db.delete(record)
    db.commit()
