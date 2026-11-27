from uuid import UUID

from fastapi import APIRouter, Query, status

from app.api.deps import DB, CurrentUser
from app.modules.notifications import service as notification_service
from app.modules.notifications.schemas import (
    MarkAllReadResponse,
    NotificationPage,
    NotificationRead,
    NotificationReadUpdate,
)

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=NotificationPage)
def list_my_notifications(
    db: DB,
    user: CurrentUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    unread_only: bool = False,
    category: str | None = Query(default=None, max_length=40),
):
    return notification_service.list_notifications(
        db,
        user,
        page=page,
        page_size=page_size,
        unread_only=unread_only,
        category=category,
    )


@router.patch("/{notification_id}", response_model=NotificationRead)
def update_notification_read_state(
    notification_id: UUID,
    payload: NotificationReadUpdate,
    db: DB,
    user: CurrentUser,
):
    return notification_service.set_notification_read(
        db,
        user,
        notification_id,
        is_read=payload.is_read,
    )


@router.post("/read-all", response_model=MarkAllReadResponse)
def mark_all_read(db: DB, user: CurrentUser):
    return notification_service.mark_all_notifications_read(db, user)


@router.delete("/{notification_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_notification(
    notification_id: UUID,
    db: DB,
    user: CurrentUser,
):
    notification_service.delete_notification(db, user, notification_id)
