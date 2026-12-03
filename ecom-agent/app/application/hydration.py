"""Shared grounding hydration, payload compacting, and product comparison helpers."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any
from uuid import UUID

from app.domain.catalog import (
    CatalogMetadata,
    CatalogPage,
    ProductCard,
    ProductDetail,
    RecommendationResult,
    ShopCard,
    ShopPage,
)
from app.domain.customer import OrderPage
from app.domain.seller import SellerProductSummary
from app.infrastructure.backend.errors import (
    CatalogNotFound,
    CatalogRequestError,
    CatalogUnavailable,
)

if TYPE_CHECKING:
    from app.application.tool_registry import ToolContext

MAX_DESCRIPTION_CHARS = 800
MAX_SHOP_DESCRIPTION_CHARS = 200
MAX_IMAGES_IN_PROMPT = 3
MAX_HYDRATE_ITEMS = 8
MAX_SELLER_PRODUCTS_IN_PROMPT = 20


def _compact_variant_summary(variant: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(variant, dict) or not variant:
        return {}
    keys = ("id", "sku", "price", "available_quantity", "attributes")
    return {
        key: variant[key]
        for key in keys
        if key in variant and variant[key] is not None and variant[key] != {}
    }


def compact_product_card(product: ProductCard) -> dict[str, Any]:
    """Project a ProductCard to LLM-essential fields (drops thumbnail_url, slug, category_id)."""
    payload: dict[str, Any] = {
        "id": str(product.id),
        "name": product.name,
        "min_price": str(product.min_price),
        "average_rating": product.average_rating,
        "review_count": product.review_count,
        "sold_count": product.sold_count,
    }
    if product.shop_id is not None:
        payload["shop_id"] = str(product.shop_id)
    if product.shop_name:
        payload["shop_name"] = product.shop_name
    variant = _compact_variant_summary(product.selected_variant)
    if variant:
        payload["selected_variant"] = variant
    return payload


def compact_catalog_page(result: CatalogPage | list[ProductCard]) -> Any:
    """Serialize a CatalogPage or list of ProductCards concisely for LLM tool outputs."""
    if isinstance(result, CatalogPage):
        return {
            "page": result.page,
            "page_size": result.page_size,
            "total": result.total,
            "total_pages": result.total_pages,
            "items": [compact_product_card(item) for item in result.items],
        }
    return [compact_product_card(item) for item in result]


def compact_recommendation_result(result: RecommendationResult) -> dict[str, Any]:
    """Serialize RecommendationResult with compact product projections."""
    return {
        "model_version": result.model_version,
        "strategy": result.strategy,
        "items": [
            {
                "product_id": str(item.product_id),
                "score": round(item.score, 4),
                "reasons": item.reasons,
                "product": compact_product_card(item.product),
            }
            for item in result.items
        ],
    }


def compact_shop_card(shop: ShopCard) -> dict[str, Any]:
    """Project a ShopCard to LLM-essential fields with bounded description."""
    payload: dict[str, Any] = {
        "id": str(shop.id),
        "name": shop.name,
        "status": shop.status,
        "is_on_vacation": shop.is_on_vacation,
    }
    if shop.description:
        desc = shop.description.strip()
        if desc:
            payload["description"] = (
                desc[:MAX_SHOP_DESCRIPTION_CHARS].rstrip() + "…"
                if len(desc) > MAX_SHOP_DESCRIPTION_CHARS
                else desc
            )
    return payload


def compact_shop_page(result: ShopPage | list[ShopCard]) -> Any:
    """Serialize a ShopPage or list of ShopCards concisely for LLM tool outputs."""
    if isinstance(result, ShopPage):
        return {
            "page": result.page,
            "page_size": result.page_size,
            "total": result.total,
            "total_pages": result.total_pages,
            "items": [compact_shop_card(item) for item in result.items],
        }
    return [compact_shop_card(item) for item in result]


def compact_catalog_metadata(result: CatalogMetadata) -> dict[str, Any]:
    """Strip non-essential metadata fields (slugs, timestamps, URLs) for compact LLM output."""
    def _trim(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        trimmed: list[dict[str, Any]] = []
        for entry in entries:
            item: dict[str, Any] = {}
            for key in ("id", "name", "parent_id"):
                if entry.get(key) is not None:
                    item[key] = entry[key]
            if item:
                trimmed.append(item)
        return trimmed

    return {
        "categories": _trim(result.categories),
        "brands": _trim(result.brands),
    }


def compact_order_page(result: OrderPage) -> dict[str, Any]:
    """Serialize customer OrderPage concisely while preserving all monetary & status evidence."""
    return {
        "page": result.page,
        "page_size": result.page_size,
        "total": result.total,
        "total_pages": result.total_pages,
        "items": [
            {
                "id": str(order.id),
                "order_number": order.order_number,
                "status": order.status,
                "total_amount": str(order.total_amount),
                "shipping_amount": str(order.shipping_amount),
                "shipping_policy": order.shipping_policy,
                "items": [
                    {
                        "product_id": str(line.product_id),
                        "product_name": line.product_name,
                        "quantity": line.quantity,
                        "shop_name": line.shop_name,
                    }
                    for line in order.items
                ],
            }
            for order in result.items
        ],
    }


def compact_seller_products(
    items: list[SellerProductSummary],
    *,
    limit: int = MAX_SELLER_PRODUCTS_IN_PROMPT,
) -> dict[str, Any]:
    """Bound and compact seller product lists so large catalogs do not bloat prompt context."""
    sliced = items[:limit]
    return {
        "total": len(items),
        "returned": len(sliced),
        "truncated": len(items) > limit,
        "items": [
            {
                "id": str(item.id),
                "name": item.name,
                "status": item.status,
            }
            for item in sliced
        ],
    }


def compact_product_detail(
    detail: ProductDetail,
    *,
    max_description_chars: int = MAX_DESCRIPTION_CHARS,
    max_images: int = MAX_IMAGES_IN_PROMPT,
) -> dict[str, Any]:
    """Serialize a ProductDetail with bounded description and image list for LLM prompts."""
    payload = detail.model_dump(mode="json")
    description = payload.get("description")
    if isinstance(description, str) and len(description) > max_description_chars:
        payload["description"] = description[:max_description_chars].rstrip() + "…"
    images = payload.get("images")
    if isinstance(images, list) and len(images) > max_images:
        payload["images"] = images[:max_images]
    return payload


def build_comparison_row(
    product: ProductCard,
    *,
    include_shop_name: bool = False,
) -> dict[str, Any]:
    """Build one normalized comparison row from a verified ProductCard/ProductDetail."""
    variant = product.selected_variant or {}
    row: dict[str, Any] = {
        "id": str(product.id),
        "name": product.name,
    }
    if include_shop_name:
        row["shop_name"] = product.shop_name
    row.update({
        "price": str(variant.get("price", product.min_price)),
        "average_rating": product.average_rating,
        "review_count": product.review_count,
        "sold_count": product.sold_count,
    })
    if variant.get("sku"):
        row["sku"] = variant["sku"]
    if "available_quantity" in variant:
        row["available_quantity"] = variant["available_quantity"]
    if variant.get("attributes"):
        row["attributes"] = variant["attributes"]
    return row


def build_comparison(
    products: dict[UUID, ProductCard],
    compare_ids: list[UUID],
) -> list[dict[str, Any]]:
    """Build ordered, deduplicated comparison rows for 2+ verified product IDs."""
    selected = [products[pid] for pid in dict.fromkeys(compare_ids) if pid in products]
    if len(selected) < 2:
        return []
    return [build_comparison_row(product) for product in selected]


async def hydrate_products(
    catalog: Any,
    product_ids: list[UUID],
    *,
    limit: int = MAX_HYDRATE_ITEMS,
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
        return detail if detail.id == pid else None

    results = await asyncio.gather(*(_fetch_one(pid) for pid in targets))
    found: list[ProductDetail] = []
    missing: list[UUID] = []
    for pid, detail in zip(targets, results):
        if detail is not None:
            found.append(detail)
        else:
            missing.append(pid)
    return found, missing


async def hydrate_shops(
    catalog: Any,
    shop_ids: list[UUID],
    *,
    limit: int = MAX_HYDRATE_ITEMS,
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
        return shop if shop.id == sid else None

    results = await asyncio.gather(*(_fetch_one(sid) for sid in targets))
    found: list[ShopCard] = []
    missing: list[UUID] = []
    for sid, shop in zip(targets, results):
        if shop is not None:
            found.append(shop)
        else:
            missing.append(sid)
    return found, missing


async def hydrate_verified_references(
    catalog: Any,
    ctx: ToolContext,
    *,
    product_ids: list[UUID],
    shop_ids: list[UUID],
    limit: int = 5,
) -> None:
    """Hydrate verified IDs from prior-turn state when referenced without re-fetching."""
    verified_product_ids = {
        *ctx.state.result_ids,
        *(item.id for item in ctx.state.recent_products),
    }
    if ctx.state.selected_product_id is not None:
        verified_product_ids.add(ctx.state.selected_product_id)

    missing_products = [
        pid for pid in dict.fromkeys(product_ids)
        if pid not in ctx.products and pid in verified_product_ids
    ][:limit]
    if missing_products:
        found_products, _ = await hydrate_products(catalog, missing_products, limit=limit)
        for detail in found_products:
            ctx.products[detail.id] = detail

    verified_shop_ids = {item.id for item in ctx.state.recent_shops}
    missing_shops = [
        sid for sid in dict.fromkeys(shop_ids)
        if sid not in ctx.shops and sid in verified_shop_ids
    ][:limit]
    if missing_shops:
        found_shops, _ = await hydrate_shops(catalog, missing_shops, limit=limit)
        for shop in found_shops:
            ctx.shops[shop.id] = shop
