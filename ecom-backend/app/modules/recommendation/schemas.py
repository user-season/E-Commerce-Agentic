"""HTTP contracts for backend-side recommendation orchestration and serving."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DatasetExtractionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lookback_days: int = Field(default=180, ge=1, le=3650)


class TrainingJobCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_id: UUID


class RecommendationJobRead(BaseModel):
    job_id: UUID
    status: Literal["queued", "running", "succeeded", "failed"]
    stage: str
    dataset_id: str
    lookback_days: int | None = None
    result: dict[str, Any] | None
    error: str | None
    events: list[dict[str, Any]]
    created_at: datetime
    started_at: datetime | None
    heartbeat_at: datetime | None
    finished_at: datetime | None

    @classmethod
    def from_orm_job(cls, job: Any) -> "RecommendationJobRead":
        return cls(
            job_id=job.id,
            status=job.status,
            stage=job.stage,
            dataset_id=job.dataset_id,
            lookback_days=getattr(job, "lookback_days", None),
            result=job.result,
            error=job.error,
            events=job.events or [],
            created_at=job.created_at,
            started_at=job.started_at,
            heartbeat_at=job.heartbeat_at,
            finished_at=job.finished_at,
        )


class ModelSummary(BaseModel):
    model_version: str
    dataset_id: UUID
    computed_at: datetime
    artifact_schema_version: int
    evaluation_status: str


class ActiveDeploymentRead(BaseModel):
    model_version: str
    previous_model_version: str | None = None
    activated_at: datetime | None = None
    evaluation_status: str = "not_evaluated"


class ModelActivationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_version: str = Field(min_length=1, max_length=100)


class RecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    exclude_product_ids: list[UUID] = Field(default_factory=list, max_length=500)
    limit: int = Field(default=10, ge=1, le=100)


class ItemRecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seed_product_ids: list[UUID] = Field(min_length=1, max_length=100)
    exclude_product_ids: list[UUID] = Field(default_factory=list, max_length=500)
    limit: int = Field(default=8, ge=1, le=50)


class RecommendationItem(BaseModel):
    product_id: UUID
    score: float = Field(ge=0, le=1)
    reasons: list[str]
    product: dict[str, Any]


class RecommendationResponse(BaseModel):
    model_version: str | None
    strategy: str
    items: list[RecommendationItem] = Field(default_factory=list)
