from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    message: str = Field(min_length=1, max_length=4000)
    conversation_id: UUID | None = None

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        if not value:
            raise ValueError("message must not be blank")
        return value


class SearchProductsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    search: str | None = Field(default=None, max_length=100)
    category_id: UUID | None = None
    min_price: Decimal | None = Field(default=None, ge=0)
    max_price: Decimal | None = Field(default=None, ge=0)
    min_rating: Decimal | None = Field(default=None, ge=0, le=5)
    min_sold: int | None = Field(default=None, ge=0)
    brand: str | None = Field(default=None, min_length=1, max_length=100)
    attributes: dict[str, str] | None = Field(default=None, max_length=8)
    in_stock: bool | None = None
    sort: Literal["newest", "price_asc", "price_desc"] = "newest"
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=8, ge=1, le=20)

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
    def price_range_is_valid(self) -> "SearchProductsArgs":
        if (self.min_price is not None and self.max_price is not None
                and self.min_price > self.max_price):
            raise ValueError("min_price must not exceed max_price")
        return self

    def backend_params(self) -> dict[str, Any]:
        params = {
            key: str(value) if isinstance(value, (Decimal, UUID)) else value
            for key, value in self.model_dump(exclude_none=True).items()
        }
        return {key: value for key, value in params.items() if key != "attributes" or value}


class ShopSearchArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    search: str | None = Field(default=None, max_length=200)
    product_search: str | None = Field(default=None, max_length=100)
    category_id: UUID | None = None
    min_price: Decimal | None = Field(default=None, ge=0)
    max_price: Decimal | None = Field(default=None, ge=0)
    min_rating: Decimal | None = Field(default=None, ge=0, le=5)
    min_sold: int | None = Field(default=None, ge=0)
    brand: str | None = Field(default=None, min_length=1, max_length=100)
    attributes: dict[str, str] | None = Field(default=None, max_length=8)
    in_stock: bool | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=5, ge=1, le=20, strict=True)

    @field_validator("attributes")
    @classmethod
    def shop_variant_attributes_are_bounded(
        cls, value: dict[str, str] | None
    ) -> dict[str, str] | None:
        if value is not None and any(
            not key.strip() or len(key) > 40 or len(item) > 80 for key, item in value.items()
        ):
            raise ValueError("variant attribute names and values must be bounded")
        return value

    @model_validator(mode="after")
    def price_range_is_valid(self) -> "ShopSearchArgs":
        if (self.min_price is not None and self.max_price is not None
                and self.min_price > self.max_price):
            raise ValueError("min_price must not exceed max_price")
        return self

    def backend_params(self) -> dict[str, Any]:
        params = {
            key: str(value) if isinstance(value, (Decimal, UUID)) else value
            for key, value in self.model_dump(exclude_none=True).items()
        }
        return {key: value for key, value in params.items() if key != "attributes" or value}


class ProductDetailArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: UUID


class ProductReviewsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: UUID
    page: int = Field(default=1, ge=1, strict=True)
    page_size: int = Field(default=5, ge=1, le=100, strict=True)


class CatalogMetadataArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["all", "categories", "brands"] = "all"


class PageMeta(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int


class ConversationState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filters: SearchProductsArgs = Field(default_factory=SearchProductsArgs)
    result_ids: list[UUID] = Field(default_factory=list, max_length=20)
    selected_product_id: UUID | None = None
    selected_variant_id: UUID | None = None
    pending_clarification: str | None = Field(default=None, max_length=300)

    def model_filters(self) -> dict[str, Any]:
        return self.filters.model_dump(mode="json", exclude_none=True)

    def merge_filters(
        self, updates: dict[str, Any], clear_fields: set[str] | frozenset[str] = frozenset()
    ) -> "ConversationState":
        filter_fields = set(SearchProductsArgs.model_fields) - {"sort", "page", "page_size"}
        if set(updates) - set(SearchProductsArgs.model_fields) or clear_fields - filter_fields:
            raise ValueError("Invalid filter update field")
        if {key for key, value in updates.items() if value is not None} & clear_fields:
            raise ValueError("A filter cannot be set and cleared in the same update")
        data = self.filters.model_dump(exclude_unset=False)
        data.update({key: value for key, value in updates.items() if value is not None})
        data.update({key: None for key in clear_fields})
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


class ShopPage(PageMeta):
    items: list[ShopCard]


class CatalogMetadata(BaseModel):
    categories: list[dict[str, Any]] = Field(default_factory=list)
    brands: list[dict[str, Any]] = Field(default_factory=list)


class ChatResponse(BaseModel):
    conversation_id: UUID
    answer: str
    products: list[ProductCard] = Field(default_factory=list)
    shops: list[ShopCard] = Field(default_factory=list)
    applied_filters: dict[str, Any] = Field(default_factory=dict)
    clarification: str | None = None
    comparison: list[dict[str, Any]] = Field(default_factory=list)


class StoredMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
