from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.domain.catalog import PageMeta


class SellerShopSummary(BaseModel):
    id: UUID
    owner_id: UUID
    name: str
    slug: str
    description: str | None = None
    status: str
    is_on_vacation: bool = False


class SellerApplicationSummary(BaseModel):
    id: UUID
    shop_name: str
    slug: str
    business_type: str
    status: str
    rejection_reason: str | None = None
    reviewed_at: str | None = None
    created_at: str | None = None


class SellerProductsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shop_id: UUID
    status: Literal["draft", "pending", "approved", "rejected"] | None = None
    search: str | None = Field(default=None, max_length=100)


class SellerProductSummary(BaseModel):
    id: UUID
    shop_id: UUID
    category_id: UUID
    brand_id: UUID | None = None
    name: str
    slug: str
    description: str | None = None
    status: str


class SellerVariantSummary(BaseModel):
    id: UUID
    sku: str
    price: Decimal
    attributes: dict[str, Any] = Field(default_factory=dict)
    is_active: bool = True
    quantity_on_hand: int = 0
    quantity_reserved: int = 0
    available_quantity: int = 0


class SellerProductDetailSummary(SellerProductSummary):
    variants: list[SellerVariantSummary] = Field(default_factory=list)
    images: list[dict[str, Any]] = Field(default_factory=list)
    rejection_reason: str | None = None


class SellerLowStockArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shop_id: UUID
    threshold: int = Field(
        default=5,
        ge=0,
        le=1000,
        strict=True,
        description="Maximum available quantity to alert on (e.g., 5).",
    )
    limit: int = Field(default=20, ge=1, le=50, strict=True)


class LowStockVariantItem(BaseModel):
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


class SellerOrdersArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shop_id: UUID
    status: Literal["PENDING", "CONFIRMED", "PROCESSING", "SHIPPED", "DELIVERED", "CANCELLED"] | None = None
    page: int = Field(default=1, ge=1, strict=True)
    page_size: int = Field(default=10, ge=1, le=20, strict=True)


class SanitizedSellerOrderItem(BaseModel):
    product_id: UUID
    product_name: str
    sku_snapshot: str
    attributes_snapshot: dict[str, Any] = Field(default_factory=dict)
    unit_price: Decimal
    quantity: int
    total_amount: Decimal


class SanitizedSellerOrder(BaseModel):
    id: UUID
    order_id: UUID
    order_number: str
    status: str
    subtotal_amount: Decimal
    customer_name: str
    shipping_region: dict[str, str] = Field(default_factory=dict)
    items: list[SanitizedSellerOrderItem] = Field(default_factory=list)


class SanitizedSellerOrderPage(PageMeta):
    items: list[SanitizedSellerOrder] = Field(default_factory=list)


class SellerAnalyticsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shop_id: UUID
    days: int = Field(
        default=30,
        ge=1,
        le=365,
        strict=True,
        description="Lookback window in days (e.g., 7, 30, 90).",
    )
    low_stock_threshold: int = Field(
        default=5,
        ge=0,
        le=1000,
        strict=True,
        description="Available quantity threshold for counting low-stock active variants (e.g., 5).",
    )


class TopSellingProductSummary(BaseModel):
    product_id: UUID
    product_name: str
    units_sold: int
    revenue: Decimal


class LowRatedProductSummary(BaseModel):
    product_id: UUID
    product_name: str
    average_rating: float
    review_count: int


class SellerAnalyticsSummary(BaseModel):
    shop_id: UUID
    shop_name: str
    status: str
    is_on_vacation: bool = False
    period_days: int
    revenue_delivered: Decimal
    revenue_in_progress: Decimal
    total_orders: int
    orders_by_status: dict[str, int] = Field(default_factory=dict)
    cancellation_rate: float
    products_by_status: dict[str, int] = Field(default_factory=dict)
    low_stock_variant_count: int
    average_rating: float
    review_count: int
    top_products: list[TopSellingProductSummary] = Field(default_factory=list)
    lowest_rated_products: list[LowRatedProductSummary] = Field(default_factory=list)


class SellerConversationsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shop_id: UUID
    limit: int = Field(default=10, ge=1, le=20, strict=True)
    offset: int = Field(default=0, ge=0, strict=True)


class SellerConversationMessagesArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: UUID
    limit: int = Field(default=20, ge=1, le=50, strict=True)


class SanitizedShopMessage(BaseModel):
    id: UUID
    sender_role: Literal["customer", "shop"]
    sender_name: str
    body: str
    created_at: str


class SanitizedShopConversation(BaseModel):
    id: UUID
    shop_id: UUID
    shop_name: str
    customer_name: str
    messages: list[SanitizedShopMessage] = Field(default_factory=list)


class SellerPolicyArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: Literal[
        "all",
        "seller_onboarding",
        "product_moderation",
        "order_fulfillment",
        "shop_vacation",
        "shipping",
        "returns",
        "cancellation",
        "payment",
        "warranty",
        "privacy",
    ] = "all"
