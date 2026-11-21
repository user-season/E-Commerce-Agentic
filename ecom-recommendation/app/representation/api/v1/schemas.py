"""HTTP request and response contracts."""

from uuid import UUID

from pydantic import BaseModel, Field


class TrainingJobCreate(BaseModel):
    dataset_id: UUID


class RecommendationRequest(BaseModel):
    seed_product_ids: list[UUID] = Field(max_length=100)
    exclude_product_ids: list[UUID] = Field(default_factory=list, max_length=500)
    limit: int = Field(default=10, ge=1, le=100)


class RecommendationItem(BaseModel):
    product_id: UUID
    score: float = Field(ge=0, le=1)
    reasons: list[str]


class RecommendationResponse(BaseModel):
    model_version: str
    strategy: str
    items: list[RecommendationItem]


class DeploymentUpdate(BaseModel):
    model_version: str = Field(min_length=1, max_length=100)
