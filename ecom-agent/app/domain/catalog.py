from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class PageMeta(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int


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
    model_config = {"extra": "forbid"}

    product_id: UUID


class CompareProductsArgs(BaseModel):
    model_config = {"extra": "forbid"}

    product_ids: list[UUID] = Field(
        min_length=2,
        max_length=5,
        description="2 to 5 verified product IDs to fetch fresh details for and compare side-by-side.",
    )

    @field_validator("product_ids")
    @classmethod
    def require_at_least_two_unique_products(cls, value: list[UUID]) -> list[UUID]:
        unique = list(dict.fromkeys(value))
        if len(unique) < 2:
            raise ValueError("product_ids must contain at least 2 distinct product IDs")
        return unique


class ProductReviewsArgs(BaseModel):
    model_config = {"extra": "forbid"}

    product_id: UUID
    page: int = Field(default=1, ge=1, strict=True)
    page_size: int = Field(default=5, ge=1, le=100, strict=True)


class CatalogMetadataArgs(BaseModel):
    model_config = {"extra": "forbid"}

    kind: Literal["all", "categories", "brands"] = "all"


class RecommendationsArgs(BaseModel):
    model_config = {"extra": "forbid"}

    mode: Literal["personal", "similar"] = "personal"
    seed_product_ids: list[UUID] | None = Field(default=None, max_length=20)
    limit: int = Field(default=6, ge=1, le=20, strict=True)

    @model_validator(mode="after")
    def validate_mode_seeds(self) -> "RecommendationsArgs":
        if self.mode == "similar" and not self.seed_product_ids:
            raise ValueError("seed_product_ids is required when mode is 'similar'")
        return self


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
    id: UUID | None = None
    rating: int
    comment: str | None
    created_at: str
    seller_reply: str | None = None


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
