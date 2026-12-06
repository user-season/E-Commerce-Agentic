from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SellerApplicationCreate(BaseModel):
    shop_name: str = Field(min_length=3, max_length=200)
    slug: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=220)
    business_type: str = Field(pattern=r"^(individual|company)$")


class SellerApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    applicant_id: UUID
    shop_name: str
    slug: str
    business_type: str
    status: str
    rejection_reason: str | None
    reviewed_at: datetime | None
    created_at: datetime


class ShopRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_id: UUID
    name: str
    slug: str
    description: str | None
    status: str
    is_on_vacation: bool


class ShopPage(BaseModel):
    items: list[ShopRead]
    page: int
    page_size: int
    total: int
    total_pages: int


class ShopUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    is_on_vacation: bool | None = None


class MessageCreate(BaseModel):
    body: str = Field(min_length=1, max_length=4000)


class MessageRead(BaseModel):
    id: UUID
    conversation_id: UUID
    sender_id: UUID
    sender_name: str
    body: str
    created_at: datetime


class ConversationRead(BaseModel):
    id: UUID
    shop_id: UUID
    shop_name: str
    customer_id: UUID
    customer_name: str
    customer_email: str
    messages: list[MessageRead]


class MemberInvite(BaseModel):
    user_id: UUID
    role: str = Field(default="STAFF", pattern=r"^(STAFF|MANAGER)$")


class RejectRequest(BaseModel):
    reason: str = Field(min_length=4, max_length=1000)


class TopSellingProductRead(BaseModel):
    product_id: UUID
    product_name: str
    units_sold: int
    revenue: Decimal


class LowRatedProductRead(BaseModel):
    product_id: UUID
    product_name: str
    average_rating: float
    review_count: int


class SellerDailyPointRead(BaseModel):
    date: str
    revenue_delivered: Decimal = Decimal("0.00")
    revenue_in_progress: Decimal = Decimal("0.00")
    total_orders: int = 0
    delivered_orders: int = 0
    cancelled_orders: int = 0


class SellerAnalyticsRead(BaseModel):
    shop_id: UUID
    shop_name: str
    status: str
    is_on_vacation: bool
    period_days: int
    revenue_delivered: Decimal
    revenue_in_progress: Decimal
    previous_revenue_delivered: Decimal = Decimal("0.00")
    revenue_growth_pct: float | None = None
    total_orders: int
    previous_total_orders: int = 0
    orders_growth_pct: float | None = None
    average_order_value: Decimal = Decimal("0.00")
    orders_by_status: dict[str, int]
    cancellation_rate: float
    products_by_status: dict[str, int]
    low_stock_variant_count: int
    average_rating: float
    review_count: int
    top_products: list[TopSellingProductRead] = Field(default_factory=list)
    lowest_rated_products: list[LowRatedProductRead] = Field(default_factory=list)
    daily_series: list[SellerDailyPointRead] = Field(default_factory=list)
