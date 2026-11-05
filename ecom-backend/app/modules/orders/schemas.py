from decimal import Decimal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class CheckoutRequest(BaseModel):
    address_id: UUID
    payment_method: str = "COD"
    # Omitted means checkout every cart line; an explicit list checks out only those lines.
    cart_item_ids: list[UUID] | None = None


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    order_number: str
    status: str
    total_amount: Decimal


class OrderItemSummary(BaseModel):
    product_id: UUID
    product_name: str
    sku_snapshot: str
    quantity: int
    shop_id: UUID
    shop_name: str


class OrderSummary(OrderRead):
    items: list[OrderItemSummary] = Field(default_factory=list)


class ShopOrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    order_id: UUID
    shop_id: UUID
    status: str
    subtotal_amount: Decimal


class OrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    product_id: UUID
    product_name: str
    sku_snapshot: str
    attributes_snapshot: dict
    unit_price: Decimal
    quantity: int
    total_amount: Decimal


class ShopOrderDetail(BaseModel):
    order: ShopOrderRead
    shop_name: str
    items: list[OrderItemRead]


class OrderDetail(BaseModel):
    order: OrderRead
    shop_orders: list[ShopOrderDetail]
    shipping_address: dict
