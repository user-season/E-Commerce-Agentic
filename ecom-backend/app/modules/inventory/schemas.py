from decimal import Decimal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator


class StockAdjustment(BaseModel):
    delta: int = Field(ge=-1000000, le=1000000)

    @field_validator("delta")
    @classmethod
    def nonzero(cls, value: int) -> int:
        if value == 0:
            raise ValueError("Adjustment must be nonzero")
        return value
    reason: str = Field(min_length=3, max_length=200)


class StockRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    variant_id: UUID
    quantity_on_hand: int
    quantity_reserved: int


class LowStockItemRead(BaseModel):
    product_id: UUID
    product_name: str
    product_status: str
    variant_id: UUID
    sku: str
    attributes: dict[str, str] = Field(default_factory=dict)
    price: Decimal
    quantity_on_hand: int
    quantity_reserved: int
    available_quantity: int
