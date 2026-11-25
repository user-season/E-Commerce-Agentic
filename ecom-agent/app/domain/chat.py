from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


ChatMode = Literal["customer", "seller"]


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    message: str = Field(min_length=1, max_length=4000)
    conversation_id: UUID | None = None
    mode: ChatMode = "customer"

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        if not value:
            raise ValueError("message must not be blank")
        return value


class _CatalogFilterBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: UUID | None = None
    min_price: Decimal | None = Field(default=None, ge=0)
    max_price: Decimal | None = Field(default=None, ge=0)
    min_rating: Decimal | None = Field(default=None, ge=0, le=5)
    min_sold: int | None = Field(default=None, ge=0)
    brand: str | None = Field(default=None, min_length=1, max_length=100)
    attributes: dict[str, str] | None = Field(default=None, max_length=8)
    in_stock: bool | None = None

    @field_validator("attributes")
    @classmethod
    def variant_attributes_are_bounded(
        cls, value: dict[str, str] | None
    ) -> dict[str, str] | None:
        if value is not None and any(
            not key.strip() or len(key) > 40 or len(item) > 80 for key, item in value.items()
        ):
            raise ValueError("variant attribute names and values must be bounded")
        return value

    @model_validator(mode="after")
    def price_range_is_valid(self) -> "_CatalogFilterBase":
        if (
            self.min_price is not None
            and self.max_price is not None
            and self.min_price > self.max_price
        ):
            raise ValueError("min_price must not exceed max_price")
        return self

    def backend_params(self) -> dict[str, Any]:
        params = {
            key: str(value) if isinstance(value, (Decimal, UUID)) else value
            for key, value in self.model_dump(exclude_none=True).items()
        }
        return {key: value for key, value in params.items() if key != "attributes" or value}


class SearchProductsArgs(_CatalogFilterBase):
    search: str | None = Field(default=None, max_length=100)
    shop_id: UUID | None = None
    sort: Literal["newest", "price_asc", "price_desc", "best_selling", "top_rated"] = "newest"
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=8, ge=1, le=20)


class ShopSearchArgs(_CatalogFilterBase):
    search: str | None = Field(default=None, max_length=200)
    product_search: str | None = Field(default=None, max_length=100)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=5, ge=1, le=20, strict=True)


class ProductDetailArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: UUID


class CompareProductsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_ids: list[UUID] = Field(min_length=2, max_length=5)

    @field_validator("product_ids")
    @classmethod
    def require_at_least_two_unique_products(cls, value: list[UUID]) -> list[UUID]:
        unique = list(dict.fromkeys(value))
        if len(unique) < 2:
            raise ValueError("product_ids must contain at least 2 distinct product IDs")
        return unique


class ProductReviewsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: UUID
    page: int = Field(default=1, ge=1, strict=True)
    page_size: int = Field(default=5, ge=1, le=100, strict=True)


class CatalogMetadataArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["all", "categories", "brands"] = "all"


class RecommendationsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["personal", "similar"] = "personal"
    seed_product_ids: list[UUID] | None = Field(default=None, max_length=20)
    limit: int = Field(default=6, ge=1, le=20, strict=True)

    @model_validator(mode="after")
    def validate_mode_seeds(self) -> "RecommendationsArgs":
        if self.mode == "similar" and not self.seed_product_ids:
            raise ValueError("seed_product_ids is required when mode is 'similar'")
        return self


class PageMeta(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int


class RecentItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    name: str = Field(min_length=1, max_length=255)


class ConversationState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filters: SearchProductsArgs = Field(default_factory=SearchProductsArgs)
    result_ids: list[UUID] = Field(default_factory=list, max_length=20)
    recent_products: list[RecentItem] = Field(default_factory=list, max_length=20)
    recent_shops: list[RecentItem] = Field(default_factory=list, max_length=20)
    selected_product_id: UUID | None = None
    selected_variant_id: UUID | None = None
    pending_clarification: str | None = Field(default=None, max_length=300)
    active_shop_id: UUID | None = None
    recent_seller_products: list[RecentItem] = Field(default_factory=list, max_length=20)
    recent_seller_orders: list[RecentItem] = Field(default_factory=list, max_length=20)

    def model_filters(self) -> dict[str, Any]:
        return self.filters.model_dump(mode="json", exclude_none=True)

    def prompt_context(self) -> dict[str, Any]:
        context: dict[str, Any] = {"filters": self.model_filters()}
        if self.recent_products:
            context["recent_products"] = [
                {"position": index, "id": str(item.id), "name": item.name}
                for index, item in enumerate(self.recent_products, 1)
            ]
        if self.recent_shops:
            context["recent_shops"] = [
                {"position": index, "id": str(item.id), "name": item.name}
                for index, item in enumerate(self.recent_shops, 1)
            ]
        if self.selected_product_id is not None:
            context["selected_product_id"] = str(self.selected_product_id)
        if self.selected_variant_id is not None:
            context["selected_variant_id"] = str(self.selected_variant_id)
        if self.pending_clarification:
            context["pending_clarification"] = self.pending_clarification
        if self.active_shop_id is not None:
            context["active_shop_id"] = str(self.active_shop_id)
        if self.recent_seller_products:
            context["recent_seller_products"] = [
                {"position": index, "id": str(item.id), "name": item.name}
                for index, item in enumerate(self.recent_seller_products, 1)
            ]
        if self.recent_seller_orders:
            context["recent_seller_orders"] = [
                {"position": index, "id": str(item.id), "name": item.name}
                for index, item in enumerate(self.recent_seller_orders, 1)
            ]
        return context

    def merge_filters(
        self,
        updates: dict[str, Any],
        clear_fields: set[str] | frozenset[str] = frozenset(),
        *,
        reset_all: bool = False,
        reset_page_on_filter_change: bool = False,
    ) -> "ConversationState":
        filter_fields = set(SearchProductsArgs.model_fields) - {"sort", "page", "page_size"}
        if set(updates) - set(SearchProductsArgs.model_fields) or clear_fields - filter_fields:
            raise ValueError("Invalid filter update field")
        if {key for key, value in updates.items() if value is not None} & clear_fields:
            raise ValueError("A filter cannot be set and cleared in the same update")
        base_filters = SearchProductsArgs() if reset_all else self.filters
        data = base_filters.model_dump(exclude_unset=False)
        non_null_updates = {key: value for key, value in updates.items() if value is not None}
        changed_query_field = reset_all or bool(clear_fields) or any(
            key in filter_fields or key == "sort" for key in non_null_updates
        )
        data.update(non_null_updates)
        data.update({key: None for key in clear_fields})
        if reset_page_on_filter_change and changed_query_field and "page" not in non_null_updates:
            data["page"] = 1
        return self.model_copy(update={"filters": SearchProductsArgs.model_validate(data)})


class ProductCard(BaseModel):
    id: UUID
    shop_id: UUID | None = None
    shop_name: str | None = None
    name: str
    slug: str
    category_id: UUID
    min_price: Decimal
    average_rating: float
    review_count: int
    sold_count: int
    thumbnail_url: str | None
    selected_variant: dict[str, Any]


class CatalogPage(PageMeta):
    items: list[ProductCard]


class ProductDetail(ProductCard):
    description: str | None = None
    variants: list[dict[str, Any]] = Field(default_factory=list)
    images: list[dict[str, Any]] = Field(default_factory=list)


class PublicReview(BaseModel):
    rating: int
    comment: str | None
    created_at: str


class ReviewPage(PageMeta):
    average_rating: float
    review_count: int
    items: list[PublicReview]


class ShopCard(BaseModel):
    id: UUID
    name: str
    slug: str
    description: str | None = None
    status: str
    is_on_vacation: bool = False


class ShopPage(PageMeta):
    items: list[ShopCard]


class CatalogMetadata(BaseModel):
    categories: list[dict[str, Any]] = Field(default_factory=list)
    brands: list[dict[str, Any]] = Field(default_factory=list)


class RecommendedProductItem(BaseModel):
    product_id: UUID
    score: float
    reasons: list[str] = Field(default_factory=list)
    product: ProductCard


class RecommendationResult(BaseModel):
    model_version: str | None = None
    strategy: str
    items: list[RecommendedProductItem] = Field(default_factory=list)


class ChatResponse(BaseModel):
    conversation_id: UUID
    mode: ChatMode = "customer"
    answer: str
    products: list[ProductCard] = Field(default_factory=list)
    shops: list[ShopCard] = Field(default_factory=list)
    applied_filters: dict[str, Any] = Field(default_factory=dict)
    clarification: str | None = None
    comparison: list[dict[str, Any]] = Field(default_factory=list)


class MyOrdersArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: int = Field(default=1, ge=1, strict=True)
    page_size: int = Field(default=10, ge=1, le=20, strict=True)


class OrderDetailArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: UUID


class CheckoutQuoteArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    address_id: UUID
    payment_method: str = Field(default="COD", min_length=1, max_length=40)
    cart_item_ids: list[UUID] = Field(min_length=1, max_length=50)


class StorePolicyArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: Literal[
        "all", "shipping", "returns", "cancellation", "payment", "warranty", "privacy",
    ] = "all"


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


class StoredMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    created_at: str | None = None


class ConversationSummary(BaseModel):
    id: UUID
    mode: ChatMode = "customer"
    title: str
    message_count: int
    created_at: str
    updated_at: str


class ConversationDetail(BaseModel):
    id: UUID
    mode: ChatMode = "customer"
    messages: list[StoredMessage] = Field(default_factory=list)
    applied_filters: dict[str, Any] = Field(default_factory=dict)
    created_at: str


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
    threshold: int = Field(default=5, ge=0, le=1000, strict=True)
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
    days: int = Field(default=30, ge=1, le=365, strict=True)
    low_stock_threshold: int = Field(default=5, ge=0, le=1000, strict=True)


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
