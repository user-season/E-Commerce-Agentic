"""Validated dataset row contracts shared by API and batch ingestion."""

from typing import Any
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class PurchaseRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: UUID
    user_id: UUID
    product_id: UUID
    purchased_at: AwareDatetime
    quantity: int = Field(gt=0, le=100_000)


class CatalogRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: UUID
    name: str = Field(min_length=1, max_length=500)
    description: str | None = Field(default=None, max_length=20_000)
    category_id: UUID | None = None
    category_path: list[str] = Field(default_factory=list, max_length=32)
    brand_id: UUID | None = None
    brand_name: str | None = Field(default=None, max_length=300)
    attributes: dict[str, Any] = Field(default_factory=dict)
    product_status: str = Field(min_length=1, max_length=50)
    shop_status: str = Field(min_length=1, max_length=50)
    variant_status: bool
    available_stock: int | None = Field(default=None, ge=0)
