"""Read-only e-commerce tool definitions and handlers registered in ToolRegistry."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.application.tool_registry import (
    ToolArgumentError,
    ToolContext,
    ToolRegistry,
    ToolSpec,
    serialize_tool_output,
)
from app.domain.catalog import (
    CatalogMetadataArgs,
    CatalogPage,
    CompareProductsArgs,
    ProductDetail,
    ProductDetailArgs,
    ProductReviewsArgs,
    RecommendationsArgs,
    SearchProductsArgs,
    ShopCard,
    ShopPage,
    ShopSearchArgs,
)
from app.domain.chat import RecentItem
from app.infrastructure.catalog_client import (
    CatalogNotFound,
    CatalogRequestError,
    CatalogUnavailable,
)

logger = logging.getLogger(__name__)

_MAX_DESCRIPTION_CHARS = 800
_MAX_IMAGES_IN_PROMPT = 3
_MAX_HYDRATE_ITEMS = 8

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

CLEARABLE_FILTERS: tuple[str, ...] = (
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
)


class AttributeEntrySchema(BaseModel):
    """Strict-compatible key/value representation of variant attributes."""

    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=1, max_length=40)
    value: str = Field(max_length=80)


class _StrictFilterToolArgs(BaseModel):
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
    page: int | None = Field(default=None, ge=1)
    page_size: int | None = Field(default=None, ge=1, le=20)


class ShopSearchToolSchema(_StrictFilterToolArgs):
    search: str | None = Field(default=None, max_length=200)
    product_search: str | None = Field(default=None, max_length=100)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=20)


class ProductDetailToolSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: str = Field(min_length=1, max_length=36)


class CompareProductsToolSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_ids: list[str] = Field(
        min_length=2,
        max_length=5,
        description="2 to 5 verified product IDs to fetch fresh details for and compare side-by-side.",
    )


class ProductReviewsToolSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: str = Field(min_length=1, max_length=36)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)


class RecommendationsToolSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["personal", "similar"]
    seed_product_ids: list[str] | None = Field(default=None, max_length=20)
    limit: int = Field(ge=1, le=20)


def _page_items(result: Any) -> list[Any]:
    return result.items if isinstance(result, (CatalogPage, ShopPage)) else result


def _parse_optional_uuid(raw: Any) -> UUID | None:
    if isinstance(raw, UUID):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            return UUID(raw.strip())
        except ValueError:
            return None
    return None


def _compact_product_detail(detail: ProductDetail) -> dict[str, Any]:
    payload = detail.model_dump(mode="json")
    description = payload.get("description")
    if isinstance(description, str) and len(description) > _MAX_DESCRIPTION_CHARS:
        payload["description"] = description[:_MAX_DESCRIPTION_CHARS].rstrip() + "…"
    images = payload.get("images")
    if isinstance(images, list) and len(images) > _MAX_IMAGES_IN_PROMPT:
        payload["images"] = images[:_MAX_IMAGES_IN_PROMPT]
    return payload


def _comparison_row(detail: ProductDetail) -> dict[str, Any]:
    variant = detail.selected_variant or {}
    row: dict[str, Any] = {
        "id": str(detail.id),
        "name": detail.name,
        "shop_name": detail.shop_name,
        "price": str(variant.get("price", detail.min_price)),
        "average_rating": detail.average_rating,
        "review_count": detail.review_count,
        "sold_count": detail.sold_count,
    }
    if variant.get("sku"):
        row["sku"] = variant["sku"]
    if "available_quantity" in variant:
        row["available_quantity"] = variant["available_quantity"]
    if variant.get("attributes"):
        row["attributes"] = variant["attributes"]
    return row


def _map_tool_attributes(arguments: dict[str, Any], tool_name: str) -> dict[str, Any]:
    entries = arguments.get("attributes")
    if entries is None:
        return arguments
    if not isinstance(entries, list) or any(
        not isinstance(entry, dict)
        or set(entry) != {"key", "value"}
        or not isinstance(entry["key"], str)
        or not isinstance(entry["value"], str)
        for entry in entries
    ):
        raise ToolArgumentError(f"Invalid {tool_name} attributes")
    keys = [entry["key"] for entry in entries]
    if len(keys) != len(set(keys)):
        raise ToolArgumentError(f"Duplicate {tool_name} attribute keys")
    return {**arguments, "attributes": {entry["key"]: entry["value"] for entry in entries}}


async def _hydrate_products(
    catalog: Any,
    product_ids: list[UUID],
    *,
    limit: int = _MAX_HYDRATE_ITEMS,
) -> tuple[list[ProductDetail], list[UUID]]:
    """Fetch public details for product IDs concurrently, skipping unavailable/missing entries."""
    if not product_ids or not hasattr(catalog, "get_product_detail"):
        return [], []
    targets = list(dict.fromkeys(product_ids))[:limit]

    async def _fetch_one(pid: UUID) -> ProductDetail | None:
        try:
            detail = await catalog.get_product_detail(str(pid))
        except (CatalogNotFound, CatalogRequestError, CatalogUnavailable):
            return None
        if detail.id != pid:
            return None
        return detail

    results = await asyncio.gather(*(_fetch_one(pid) for pid in targets))
    found: list[ProductDetail] = []
    missing: list[UUID] = []
    for pid, detail in zip(targets, results):
        if detail is not None:
            found.append(detail)
        else:
            missing.append(pid)
    return found, missing


async def _hydrate_shops(
    catalog: Any,
    shop_ids: list[UUID],
    *,
    limit: int = _MAX_HYDRATE_ITEMS,
) -> tuple[list[ShopCard], list[UUID]]:
    """Fetch public details for shop IDs concurrently, skipping inactive/missing shops."""
    if not shop_ids or not hasattr(catalog, "get_shop_detail"):
        return [], []
    targets = list(dict.fromkeys(shop_ids))[:limit]

    async def _fetch_one(sid: UUID) -> ShopCard | None:
        try:
            shop = await catalog.get_shop_detail(str(sid))
        except (CatalogNotFound, CatalogRequestError, CatalogUnavailable):
            return None
        if shop.id != sid:
            return None
        return shop

    results = await asyncio.gather(*(_fetch_one(sid) for sid in targets))
    found: list[ShopCard] = []
    missing: list[UUID] = []
    for sid, shop in zip(targets, results):
        if shop is not None:
            found.append(shop)
        else:
            missing.append(sid)
    return found, missing


async def _handle_search_products(arguments: dict[str, Any], ctx: ToolContext) -> str:
    arguments = _map_tool_attributes(arguments, "search_products")
    clear_filters = arguments.pop("clear_filters", [])
    reset_filters = arguments.pop("reset_filters", False)
    if not isinstance(reset_filters, bool):
        raise ToolArgumentError("Invalid search_products reset_filters")
    if not isinstance(clear_filters, list) or any(
        not isinstance(field, str) or field not in CLEARABLE_FILTERS
        for field in clear_filters
    ):
        raise ToolArgumentError("Invalid search_products clear_filters")
    for field in ("sort", "page", "page_size"):
        if arguments.get(field) is None:
            arguments.pop(field, None)
    update_fields = SearchProductsArgs.model_validate(arguments).model_dump(exclude_unset=True)
    explicitly_set = {key for key, value in arguments.items() if value is not None}
    clear_set = set(clear_filters)
    overlapping = explicitly_set & clear_set
    if overlapping:
        logger.info(
            "Normalized overlapping search_products clear_filters=%s with new values",
            sorted(overlapping),
        )
    effective_clear_filters = frozenset(clear_set - explicitly_set)
    ctx.state = ctx.state.merge_filters(
        update_fields,
        effective_clear_filters,
        reset_all=reset_filters,
        reset_page_on_filter_change=True,
    )
    result = await ctx.catalog.search(ctx.state.filters)
    product_items = _page_items(result)
    ctx.products.update({product.id: product for product in product_items})
    ctx.state = ctx.state.model_copy(update={
        "result_ids": [product.id for product in product_items[:20]],
        "recent_products": [
            RecentItem(id=product.id, name=product.name) for product in product_items[:20]
        ],
    })
    return serialize_tool_output(result)


async def _handle_get_product_detail(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = ProductDetailArgs.model_validate(arguments)
    detail = await ctx.catalog.get_product_detail(str(args.product_id))
    if detail.id != args.product_id:
        raise ValueError("Catalog returned a different product than requested")
    ctx.products[detail.id] = detail
    selected_variant_id = _parse_optional_uuid(
        detail.selected_variant.get("id") if isinstance(detail.selected_variant, dict) else None
    )
    ctx.state = ctx.state.model_copy(update={
        "selected_product_id": detail.id,
        "selected_variant_id": selected_variant_id,
    })
    return serialize_tool_output(_compact_product_detail(detail))


async def _handle_compare_products(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = CompareProductsArgs.model_validate(arguments)
    details, missing = await _hydrate_products(ctx.catalog, args.product_ids, limit=5)
    for detail in details:
        ctx.products[detail.id] = detail
    rows = [_comparison_row(detail) for detail in details]
    attr_keys: list[str] = []
    seen_keys: set[str] = set()
    for row in rows:
        attrs = row.get("attributes")
        if isinstance(attrs, dict):
            for key in attrs:
                if key not in seen_keys:
                    seen_keys.add(key)
                    attr_keys.append(str(key))
    return serialize_tool_output({
        "comparable": len(rows) >= 2,
        "items": rows,
        "attribute_keys": attr_keys,
        "missing_product_ids": [str(pid) for pid in missing],
    })


async def _handle_get_product_reviews(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = ProductReviewsArgs.model_validate(arguments)
    if args.product_id not in ctx.products:
        detail = await ctx.catalog.get_product_detail(str(args.product_id))
        if detail.id != args.product_id:
            raise ValueError("Catalog returned a different product than requested")
        ctx.products[detail.id] = detail
    result = await ctx.catalog.get_product_reviews(
        str(args.product_id), page=args.page, page_size=args.page_size,
    )
    return serialize_tool_output(result)


async def _handle_search_shops(arguments: dict[str, Any], ctx: ToolContext) -> str:
    arguments = _map_tool_attributes(arguments, "search_shops")
    args = ShopSearchArgs.model_validate(arguments)
    result = await ctx.catalog.search_shops(args)
    shop_items = _page_items(result)
    ctx.shops.update({shop.id: shop for shop in shop_items})
    ctx.state = ctx.state.model_copy(update={
        "recent_shops": [RecentItem(id=shop.id, name=shop.name) for shop in shop_items[:20]],
    })
    return serialize_tool_output(result)


async def _handle_get_catalog_metadata(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = CatalogMetadataArgs.model_validate(arguments)
    result = await ctx.catalog.get_catalog_metadata(args.kind)
    return serialize_tool_output(result)


async def _handle_get_recommendations(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = RecommendationsArgs.model_validate(arguments)
    result = await ctx.catalog.get_recommendations(args, access_token=ctx.access_token)
    rec_products = [item.product for item in result.items]
    ctx.products.update({product.id: product for product in rec_products})
    if rec_products:
        ctx.state = ctx.state.model_copy(update={
            "result_ids": [product.id for product in rec_products[:20]],
            "recent_products": [
                RecentItem(id=product.id, name=product.name) for product in rec_products[:20]
            ],
        })
    return serialize_tool_output(result)


def build_catalog_tool_registry() -> ToolRegistry:
    """Create the public catalog read-only ToolRegistry."""
    return ToolRegistry([
        ToolSpec(
            name="search_products",
            description="Search publicly listed products in the store catalog, optionally filtered by shop_id.",
            args_model=SearchProductsToolSchema,
            handler=_handle_search_products,
            status_message="Đang tìm kiếm sản phẩm phù hợp…",
            parallel_safe=False,
        ),
        ToolSpec(
            name="get_product_detail",
            description="Get details for a publicly available product. Use when the customer asks about a specific product.",
            args_model=ProductDetailToolSchema,
            handler=_handle_get_product_detail,
            status_message="Đang xem chi tiết và tồn kho sản phẩm…",
            parallel_safe=True,
        ),
        ToolSpec(
            name="compare_products",
            description=(
                "Fetch fresh details and build a normalized side-by-side comparison for 2 to 5 verified product IDs. "
                "Prefer this tool whenever the customer asks to compare multiple products."
            ),
            args_model=CompareProductsToolSchema,
            handler=_handle_compare_products,
            status_message="Đang đối chiếu thông số và giá các sản phẩm…",
            parallel_safe=True,
        ),
        ToolSpec(
            name="get_product_reviews",
            description="Get the public review summary for a product. First verify the product with search_products or get_product_detail.",
            args_model=ProductReviewsToolSchema,
            handler=_handle_get_product_reviews,
            status_message="Đang đọc đánh giá từ người mua…",
            parallel_safe=True,
        ),
        ToolSpec(
            name="search_shops",
            description="Search active public shops, optionally by the public products they sell.",
            args_model=ShopSearchToolSchema,
            handler=_handle_search_shops,
            status_message="Đang tìm kiếm cửa hàng…",
            parallel_safe=True,
        ),
        ToolSpec(
            name="get_catalog_metadata",
            description="List public product categories and/or brands.",
            args_model=CatalogMetadataArgs,
            handler=_handle_get_catalog_metadata,
            status_message="Đang kiểm tra danh mục và thương hiệu…",
            parallel_safe=True,
        ),
        ToolSpec(
            name="get_recommendations",
            description=(
                "Get product recommendations: use mode='personal' for recommendations based on the "
                "customer's delivered purchase history, or mode='similar' with verified seed_product_ids "
                "for frequently-bought-together and similar products."
            ),
            args_model=RecommendationsToolSchema,
            handler=_handle_get_recommendations,
            status_message="Đang tìm sản phẩm gợi ý cho bạn…",
            parallel_safe=True,
        ),
    ])


CATALOG_TOOL_REGISTRY = build_catalog_tool_registry()
SEARCH_TOOL = CATALOG_TOOL_REGISTRY.definition("search_products")
