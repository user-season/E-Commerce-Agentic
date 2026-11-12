from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DatasetExtractionCreate(BaseModel):
    lookback_days: int = Field(default=180, ge=1, le=365)


class DatasetExtractionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    requested_by: UUID
    dataset_id: str
    lookback_days: int
    status: Literal["queued", "running", "succeeded", "failed"]
    stage: str
    result: dict | None
    error: str | None
    events: list[dict]
    created_at: datetime
    started_at: datetime | None
    heartbeat_at: datetime | None
    finished_at: datetime | None
