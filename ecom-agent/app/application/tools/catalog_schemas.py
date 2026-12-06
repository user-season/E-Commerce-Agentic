"""Strict OpenAI tool argument schemas for public catalog and shop search."""

from __future__ import annotations

from typing import Literal, get_args

from pydantic import BaseModel, ConfigDict, Field

ClearableFilter = Literal[
    "search",
    "category_id",
    "shop_id",
    "min_price",
    "max_price",
    "min_rating",
    "min_sold",
    "brand",
    "attributes",
    "in_stock",
]

CLEARABLE_FILTERS: tuple[str, ...] = get_args(ClearableFilter)


class AttributeEntrySchema(BaseModel):
    """Strict-compatible key/value representation of variant attributes."""

    model_config = ConfigDict(extra="forbid")

    key: str = Field(
        min_length=1,
        max_length=40,
        description="Canonical English attribute key: 'color', 'size', 'ram', 'storage', 'material', etc.",
    )
    value: str = Field(max_length=80)


class _StrictFilterToolArgs(BaseModel):
    """OpenAI-strict filter args using list[AttributeEntrySchema] instead of free-form dict."""

    model_config = ConfigDict(extra="forbid")

    category_id: str | None = None
    min_price: float | None = Field(default=None, ge=0)
    max_price: float | None = Field(default=None, ge=0)
    min_rating: float | None = Field(default=None, ge=0, le=5)
    min_sold: int | None = Field(default=None, ge=0)
    brand: str | None = Field(default=None, max_length=100)
    attributes: list[AttributeEntrySchema] | None = Field(default=None, max_length=8)
    in_stock: bool | None = None


class SearchProductsToolSchema(_StrictFilterToolArgs):
    search: str | None = Field(default=None, max_length=100)
    shop_id: str | None = None
    clear_filters: list[ClearableFilter] = Field(
        description=(
            "Filter names to clear back to null. Only list a filter here when removing it completely "
            "(leaving that field null). To replace an active filter with a new value, set the new value "
            "directly without listing that field in clear_filters."
        ),
    )
    reset_filters: bool = Field(
        description=(
            "Set true when the customer switches to a completely new product topic so previous "
            "unrelated filters (brand, category, price, attributes, shop_id) are cleared before applying new values."
        ),
    )
    sort: Literal["newest", "price_asc", "price_desc", "best_selling", "top_rated"] | None = None
    page: int | None = Field(
        default=None,
        ge=1,
        description=(
            "1-indexed page number. Always set page=1 or leave null whenever adding, changing, or "
            "clearing any search filter or sort (never copy a previous page > 1 unless the customer "
            "explicitly asks for that page)."
        ),
    )
    page_size: int | None = Field(default=None, ge=1, le=20)


class ShopSearchToolSchema(_StrictFilterToolArgs):
    search: str | None = Field(default=None, max_length=200)
    product_search: str | None = Field(default=None, max_length=100)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=20)
