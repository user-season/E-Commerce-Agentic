from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class TrainingJobCreate(BaseModel):
    dataset_id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
    max_features: int = Field(default=30_000, ge=100, le=1_000_000)
    k: int = Field(default=10, ge=1, le=100)


class TrainingJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: Literal["queued", "running", "succeeded", "failed"]
    stage: str
    dataset_id: str
    max_features: int
    k: int
    result: dict | None
    error: str | None
    events: list[dict]
    requested_by: UUID
    created_at: datetime
    started_at: datetime | None
    heartbeat_at: datetime | None
    finished_at: datetime | None
