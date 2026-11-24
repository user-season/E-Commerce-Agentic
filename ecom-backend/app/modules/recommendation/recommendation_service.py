"""Customer recommendation orchestration and public product hydration."""

from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.catalog import repository as catalog_repository
from app.modules.recommendation.client import RecommendationClient, RecommendationServiceError
from app.modules.orders.models import Order, OrderItem, ShopOrder

MAX_RECOMMENDATION_SEEDS = 100
MAX_RECOMMENDATION_EXCLUSIONS = 500


def delivered_product_history(db: Session, user_id: UUID, *, limit: int | None = None) -> list[str]:
    query = (
        select(OrderItem.product_id)
        .join(ShopOrder, ShopOrder.id == OrderItem.shop_order_id)
        .join(Order, Order.id == ShopOrder.order_id)
        .where(Order.user_id == user_id, ShopOrder.status == "DELIVERED")
        .group_by(OrderItem.product_id)
        .order_by(func.max(Order.created_at).desc(), OrderItem.product_id.asc())
    )
    if limit is not None:
        query = query.limit(limit)
    rows = db.scalars(query).all()
    return [str(product_id) for product_id in rows]


def recommend_for_user(
    db: Session,
    user_id: UUID,
    *,
    exclude_product_ids: list[UUID],
    limit: int,
    gateway: RecommendationClient | None = None,
) -> dict[str, Any]:
    purchased_ids = delivered_product_history(db, user_id)
    seed_ids = purchased_ids[:MAX_RECOMMENDATION_SEEDS]
    all_exclusions = list(dict.fromkeys(purchased_ids + [str(product_id) for product_id in exclude_product_ids]))
    if not seed_ids:
        return _popularity_fallback(db, all_exclusions, limit)
    return _recommend_from_seeds(
        db,
        seed_ids=seed_ids,
        all_exclusions=all_exclusions,
        limit=limit,
        gateway=gateway,
    )


def recommend_for_items(
    db: Session,
    seed_product_ids: list[UUID],
    *,
    exclude_product_ids: list[UUID] | None = None,
    limit: int,
    gateway: RecommendationClient | None = None,
) -> dict[str, Any]:
    seed_strs = list(dict.fromkeys(str(product_id) for product_id in seed_product_ids))[:MAX_RECOMMENDATION_SEEDS]
    extra_excludes = [str(product_id) for product_id in (exclude_product_ids or [])]
    all_exclusions = list(dict.fromkeys(seed_strs + extra_excludes))
    if not seed_strs:
        return _popularity_fallback(db, all_exclusions, limit)
    return _recommend_from_seeds(
        db,
        seed_ids=seed_strs,
        all_exclusions=all_exclusions,
        limit=limit,
        gateway=gateway,
    )


def _recommend_from_seeds(
    db: Session,
    *,
    seed_ids: list[str],
    all_exclusions: list[str],
    limit: int,
    gateway: RecommendationClient | None = None,
) -> dict[str, Any]:
    excluded_set = set(all_exclusions)
    remote_exclusions = all_exclusions[:MAX_RECOMMENDATION_EXCLUSIONS]
    try:
        result = (gateway or RecommendationClient()).recommend(seed_ids, remote_exclusions, min(limit * 3, 100))
    except RecommendationServiceError:
        return _popularity_fallback(db, all_exclusions, limit)

    candidate_ids = []
    seen = set(excluded_set)
    for item in result.get("items", []):
        product_id = _parse_uuid(item.get("product_id"))
        if product_id is None or str(product_id) in seen:
            continue
        seen.add(str(product_id))
        candidate_ids.append(product_id)

    hydrated = catalog_repository.recommendation_products(db, candidate_ids)
    output = []
    emitted: set[UUID] = set()
    for item in result.get("items", []):
        product_id = _parse_uuid(item.get("product_id"))
        if (
            product_id is None
            or str(product_id) in excluded_set
            or product_id in emitted
            or product_id not in hydrated
        ):
            continue
        product = hydrated[product_id]
        if not _has_current_stock(product):
            continue
        emitted.add(product_id)
        output.append({
            "product_id": product_id,
            "score": item.get("score", 0.0),
            "reasons": item.get("reasons", []),
            "product": _serialize_product(product),
        })
        if len(output) >= limit:
            break
    if not output:
        return _popularity_fallback(db, all_exclusions, limit)
    return {
        "model_version": result.get("model_version"),
        "strategy": result.get("strategy", "hybrid"),
        "items": output,
    }


def _popularity_fallback(db: Session, exclusions: list[str], limit: int) -> dict[str, Any]:
    excluded_ids = [_parse_uuid(product_id) for product_id in exclusions]
    excluded_ids = [product_id for product_id in excluded_ids if product_id is not None]
    popular_ids = catalog_repository.popular_product_ids(
        db, exclude_product_ids=excluded_ids, limit=min(limit * 3, 100),
    )
    hydrated = catalog_repository.recommendation_products(db, popular_ids)
    output = []
    for index, product_id in enumerate(popular_ids):
        product = hydrated.get(product_id)
        if product is None or not _has_current_stock(product):
            continue
        output.append({
            "product_id": product_id,
            "score": 1.0 / (index + 1),
            "reasons": ["popular"],
            "product": _serialize_product(product),
        })
        if len(output) >= limit:
            break
    return {"model_version": None, "strategy": "popularity_fallback", "items": output}


def _parse_uuid(value: Any) -> UUID | None:
    try:
        return UUID(str(value))
    except (TypeError, ValueError):
        return None


def _has_current_stock(product: dict[str, Any]) -> bool:
    selected = product.get("selected_variant")
    if isinstance(selected, dict):
        available = selected.get("available_quantity", 0)
    else:
        available = getattr(selected, "available_quantity", 0)
    return int(available or 0) > 0


def _serialize_product(product: dict[str, Any]) -> dict[str, Any]:
    selected = product.get("selected_variant")
    if hasattr(selected, "model_dump"):
        product = {**product, "selected_variant": selected.model_dump(mode="json")}
    else:
        product = {**product, "selected_variant": selected}
    return product
