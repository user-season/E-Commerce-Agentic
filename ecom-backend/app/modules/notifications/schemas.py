from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    category: str
    title: str
    body: str
    link_url: str | None = None
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime


class NotificationPage(BaseModel):
    items: list[NotificationRead]
    unread_count: int
    page: int
    page_size: int
    total: int
    total_pages: int


class NotificationReadUpdate(BaseModel):
    is_read: bool


class MarkAllReadResponse(BaseModel):
    updated_count: int
    unread_count: int
