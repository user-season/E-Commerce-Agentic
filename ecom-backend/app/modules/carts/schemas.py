from decimal import Decimal
from uuid import UUID
from pydantic import BaseModel, Field


class AddCartItem(BaseModel):
    variant_id: UUID
    quantity: int = Field(ge=1, le=100)


class UpdateCartItem(BaseModel):
    quantity: int = Field(ge=1, le=100)


class CartLine(BaseModel):
    id: UUID
    variant_id: UUID
    quantity: int
    unit_price: Decimal
    subtotal: Decimal
    product_name: str
    sku: str


class CartRead(BaseModel):
    items: list[CartLine]
    total: Decimal
