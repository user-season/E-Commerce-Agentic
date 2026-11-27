from decimal import Decimal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class CheckoutQuoteRequest(BaseModel):
    address_id: UUID
    payment_method: str = "COD"
    cart_item_ids: list[UUID] = Field(min_length=1, max_length=200)


class CheckoutRequest(CheckoutQuoteRequest):
    expected_total: Decimal = Field(ge=0, max_digits=18, decimal_places=2)
    quote_token: str = Field(min_length=64, max_length=64, pattern=r"^[a-f0-9]{64}$")
    idempotency_key: UUID


class DirectCheckoutQuoteRequest(BaseModel):
    address_id: UUID
    payment_method: str = "COD"
    variant_id: UUID
    quantity: int = Field(ge=1, le=99)


class DirectCheckoutRequest(DirectCheckoutQuoteRequest):
    expected_total: Decimal = Field(ge=0, max_digits=18, decimal_places=2)
    quote_token: str = Field(min_length=64, max_length=64, pattern=r"^[a-f0-9]{64}$")
    idempotency_key: UUID


class ShopQuoteRead(BaseModel):
    shop_id: UUID
    subtotal_amount: Decimal
    shipping_amount: Decimal
    total_amount: Decimal


class QuoteLineRead(BaseModel):
    cart_item_id: UUID
    quantity: int
    unit_price: Decimal
    total_amount: Decimal


class DirectQuoteLineRead(BaseModel):
    variant_id: UUID
    quantity: int
    unit_price: Decimal
    total_amount: Decimal


class CheckoutQuoteRead(BaseModel):
    quote_token: str
    subtotal_amount: Decimal
    shipping_amount: Decimal
    total_amount: Decimal
    shipping_policy: str
    shops: list[ShopQuoteRead]
    lines: list[QuoteLineRead]


class DirectCheckoutQuoteRead(BaseModel):
    quote_token: str
    subtotal_amount: Decimal
    shipping_amount: Decimal
    total_amount: Decimal
    shipping_policy: str
    shops: list[ShopQuoteRead]
    line: DirectQuoteLineRead


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    order_number: str
    status: str
    total_amount: Decimal
    shipping_amount: Decimal
    shipping_policy: str


class OrderItemSummary(BaseModel):
    product_id: UUID
    product_name: str
    sku_snapshot: str
    quantity: int
    shop_id: UUID
    shop_name: str


class OrderSummary(OrderRead):
    items: list[OrderItemSummary] = Field(default_factory=list)


class OrderPage(BaseModel):
    items: list[OrderSummary]
    page: int
    page_size: int
    total: int
    total_pages: int


class ShopOrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    order_id: UUID
    shop_id: UUID
    status: str
    subtotal_amount: Decimal


class SellerShopOrderRead(ShopOrderRead):
    order_number: str
    customer_name: str
    customer_email: str
    shipping_address: dict
    items: list["OrderItemRead"] = Field(default_factory=list)


class SellerOrderPage(BaseModel):
    items: list[SellerShopOrderRead]
    page: int
    page_size: int
    total: int
    total_pages: int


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
