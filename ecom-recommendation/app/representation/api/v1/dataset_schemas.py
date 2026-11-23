"""Dataset HTTP schema and existing snapshot validation contract."""


from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.application.dataset_schemas import CatalogRow, PurchaseRow


class SourceRange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start: AwareDatetime
    end: AwareDatetime

    @model_validator(mode="after")
    def validate_order(self) -> "SourceRange":
        if self.start > self.end:
            raise ValueError("source_range.start must not be after source_range.end")
        return self


class DatasetStagingCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str = Field(min_length=1, max_length=100)
    snapshot_at: AwareDatetime
    source_range: SourceRange
    purchase_row_count: int = Field(ge=0, le=500_000)
    catalog_row_count: int = Field(ge=1, le=200_000)

    @field_validator("source")
    @classmethod
    def validate_source(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("source must not be blank")
        return value.strip()

    @model_validator(mode="after")
    def validate_snapshot(self) -> "DatasetStagingCreate":
        if self.source_range.end > self.snapshot_at:
            raise ValueError("source_range.end must not be after snapshot_at")
        return self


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
