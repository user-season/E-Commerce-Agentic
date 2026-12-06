"""Read-only public catalog and recommendation tools registered in ToolRegistry."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from app.application.hydration import (
    build_comparison_row,
    compact_catalog_metadata,
    compact_catalog_page,
    compact_product_detail,
    compact_recommendation_result,
    compact_shop_page,
    hydrate_products,
)
from app.application.tool_registry import (
    ToolArgumentError,
    ToolContext,
    ToolRegistry,
    ToolSpec,
    serialize_tool_output,
)
from app.application.tools.catalog_schemas import (
    CLEARABLE_FILTERS,
    AttributeEntrySchema,
    ClearableFilter,
    SearchProductsToolSchema,
    ShopSearchToolSchema,
)
from app.application.tools.search_enhancer import build_relaxed_queries
from app.domain.catalog import (
    CatalogMetadataArgs,
    CatalogPage,
    CompareProductsArgs,
    ProductDetailArgs,
    ProductReviewsArgs,
    RecommendationsArgs,
    SearchProductsArgs,
    ShopPage,
    ShopSearchArgs,
)
from app.domain.chat import RecentItem

logger = logging.getLogger(__name__)

__all__ = [
    "AttributeEntrySchema",
    "CATALOG_TOOL_REGISTRY",
    "CLEARABLE_FILTERS",
    "ClearableFilter",
    "SEARCH_TOOL",
    "SearchProductsToolSchema",
    "ShopSearchToolSchema",
    "build_catalog_tool_registry",
]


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


_ATTRIBUTE_KEY_ALIASES: dict[str, str] = {
    "màu": "color",
    "mau": "color",
    "màu sắc": "color",
    "mau sac": "color",
    "colour": "color",
    "kích thước": "size",
    "kich thuoc": "size",
    "kích cỡ": "size",
    "kich co": "size",
    "cỡ": "size",
    "co": "size",
    "bộ nhớ": "storage",
    "bo nho": "storage",
    "dung lượng": "storage",
    "dung luong": "storage",
    "chất liệu": "material",
    "chat lieu": "material",
}


def _normalize_attribute_key(raw_key: str) -> str:
    cleaned = " ".join(raw_key.strip().lower().split())
    return _ATTRIBUTE_KEY_ALIASES.get(cleaned, raw_key.strip())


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
    normalized = [(_normalize_attribute_key(entry["key"]), entry["value"]) for entry in entries]
    keys = [key for key, _ in normalized]
    if len(keys) != len(set(keys)):
        raise ToolArgumentError(f"Duplicate {tool_name} attribute keys")
    return {**arguments, "attributes": dict(normalized)}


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
    if not product_items and ctx.state.filters.search:
        for relaxed_query in build_relaxed_queries(ctx.state.filters.search):
            relaxed_filters = ctx.state.filters.model_copy(update={"search": relaxed_query, "page": 1})
            fallback_result = await ctx.catalog.search(relaxed_filters)
            fallback_items = _page_items(fallback_result)
            if fallback_items:
                result = fallback_result
                product_items = fallback_items
                break
    ctx.products.update({product.id: product for product in product_items})
    ctx.state = ctx.state.model_copy(update={
        "result_ids": [product.id for product in product_items[:20]],
        "recent_products": [
            RecentItem(id=product.id, name=product.name) for product in product_items[:20]
        ],
    })
    return serialize_tool_output(compact_catalog_page(result))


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
    return serialize_tool_output(compact_product_detail(detail))


async def _handle_compare_products(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = CompareProductsArgs.model_validate(arguments)
    details, missing = await hydrate_products(ctx.catalog, args.product_ids, limit=5)
    for detail in details:
        ctx.products[detail.id] = detail
    rows = [build_comparison_row(detail, include_shop_name=True) for detail in details]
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
    if not shop_items and (args.product_search or args.brand):
        fallback_candidates: list[ShopSearchArgs] = []
        if args.brand and args.product_search:
            fallback_candidates.append(args.model_copy(update={"brand": None, "page": 1}))
            fallback_candidates.append(
                args.model_copy(update={"brand": None, "product_search": args.brand, "page": 1})
            )
        elif args.brand and not args.product_search:
            fallback_candidates.append(
                args.model_copy(update={"brand": None, "product_search": args.brand, "page": 1})
            )
        if args.product_search:
            for relaxed_query in build_relaxed_queries(args.product_search):
                fallback_candidates.append(
                    args.model_copy(update={"brand": None, "product_search": relaxed_query, "page": 1})
                )
        for candidate in fallback_candidates:
            fallback_result = await ctx.catalog.search_shops(candidate)
            fallback_items = _page_items(fallback_result)
            if fallback_items:
                result = fallback_result
                shop_items = fallback_items
                break
    ctx.shops.update({shop.id: shop for shop in shop_items})
    ctx.state = ctx.state.model_copy(update={
        "recent_shops": [RecentItem(id=shop.id, name=shop.name) for shop in shop_items[:20]],
    })
    return serialize_tool_output(compact_shop_page(result))


async def _handle_get_catalog_metadata(arguments: dict[str, Any], ctx: ToolContext) -> str:
    args = CatalogMetadataArgs.model_validate(arguments)
    result = await ctx.catalog.get_catalog_metadata(args.kind)
    return serialize_tool_output(compact_catalog_metadata(result))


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
    return serialize_tool_output(compact_recommendation_result(result))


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
            args_model=ProductDetailArgs,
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
            args_model=CompareProductsArgs,
            handler=_handle_compare_products,
            status_message="Đang đối chiếu thông số và giá các sản phẩm…",
            parallel_safe=True,
        ),
        ToolSpec(
            name="get_product_reviews",
            description="Get the public review summary for a product. First verify the product with search_products or get_product_detail.",
            args_model=ProductReviewsArgs,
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
            args_model=RecommendationsArgs,
            handler=_handle_get_recommendations,
            status_message="Đang tìm sản phẩm gợi ý cho bạn…",
            parallel_safe=True,
        ),
    ])


CATALOG_TOOL_REGISTRY = build_catalog_tool_registry()
SEARCH_TOOL = CATALOG_TOOL_REGISTRY.definition("search_products")
