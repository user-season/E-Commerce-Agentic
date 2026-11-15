"""Dataset HTTP schema and existing snapshot validation contract."""

from typing import Any
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class SourceRange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start: AwareDatetime
    end: AwareDatetime

    @model_validator(mode="after")
    def validate_order(self) -> "SourceRange":
        if self.start > self.end:
            raise ValueError("source_range.start must not be after source_range.end")
        return self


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


class DatasetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str = Field(min_length=1, max_length=100)
    snapshot_at: AwareDatetime
    source_range: SourceRange
    purchase_rows: list[PurchaseRow] = Field(min_length=1, max_length=500_000)
    catalog_rows: list[CatalogRow] = Field(min_length=1, max_length=200_000)

    @field_validator("source")
    @classmethod
    def validate_source(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("source must not be blank")
        return value.strip()

    @model_validator(mode="after")
    def validate_snapshot(self) -> "DatasetCreate":
        catalog_ids = [row.product_id for row in self.catalog_rows]
        if len(catalog_ids) != len(set(catalog_ids)):
            raise ValueError("catalog_rows must contain unique product_id values")
        catalog_id_set = set(catalog_ids)
        missing = {row.product_id for row in self.purchase_rows} - catalog_id_set
        if missing:
            raise ValueError("Every purchase product_id must have a catalog row")
        for row in self.purchase_rows:
            if not self.source_range.start <= row.purchased_at <= self.source_range.end:
                raise ValueError("purchase timestamps must be within source_range")
            if row.purchased_at > self.snapshot_at:
                raise ValueError("purchase timestamps must not be after snapshot_at")
        if self.source_range.end > self.snapshot_at:
            raise ValueError("source_range.end must not be after snapshot_at")
        return self
