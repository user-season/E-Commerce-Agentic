from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.domain.catalog import PageMeta


class MyOrdersArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: int = Field(default=1, ge=1, strict=True)
    page_size: int = Field(default=10, ge=1, le=20, strict=True)


class OrderDetailArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: UUID


class StorePolicyArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: Literal[
        "all", "shipping", "returns", "cancellation", "payment", "warranty", "privacy",
    ] = "all"


class CheckoutQuoteArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    address_id: UUID
    payment_method: str = Field(
        default="COD",
        min_length=1,
        max_length=40,
        description="Payment method. NAOH Shop currently supports 'COD' only; always pass 'COD' without asking the customer.",
    )
    cart_item_ids: list[UUID] = Field(min_length=1, max_length=50)


class CartLine(BaseModel):
    id: UUID
    variant_id: UUID
    quantity: int
    unit_price: Decimal
    subtotal: Decimal
    product_id: UUID
    product_slug: str
    product_name: str
    shop_id: UUID
    shop_name: str
    sku: str
    attributes: dict[str, str] = Field(default_factory=dict)
    available_quantity: int
    image_url: str | None = None


class CartSummary(BaseModel):
    items: list[CartLine] = Field(default_factory=list)
    total: Decimal = Decimal(0)


class OrderItemSummary(BaseModel):
    product_id: UUID
    product_name: str
    sku_snapshot: str
    quantity: int
    shop_id: UUID
    shop_name: str


class OrderSummary(BaseModel):
    id: UUID
    order_number: str
    status: str
    total_amount: Decimal
    shipping_amount: Decimal
    shipping_policy: str
    items: list[OrderItemSummary] = Field(default_factory=list)


class OrderPage(PageMeta):
    items: list[OrderSummary] = Field(default_factory=list)


class CustomerAddress(BaseModel):
    id: UUID
    label: str | None = None
    recipient_name: str | None = None
    province: str | None = None
    district: str | None = None
    ward: str | None = None
    is_default: bool = False


class CheckoutQuoteSummary(BaseModel):
    subtotal_amount: Decimal
    shipping_amount: Decimal
    total_amount: Decimal
    shipping_policy: str
    shops: list[dict[str, Any]] = Field(default_factory=list)
    lines: list[dict[str, Any]] = Field(default_factory=list)
