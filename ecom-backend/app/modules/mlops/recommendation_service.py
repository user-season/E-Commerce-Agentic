"""Customer recommendation orchestration and public product hydration."""

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.catalog import repository as catalog_repository
from app.modules.mlops.client import MlopsClient, MlopsError
from app.modules.orders.models import Order, OrderItem, ShopOrder


class RecommendationUnavailable(RuntimeError):
    """The MLOps serving request could not be completed."""


def delivered_product_history(db: Session, user_id: UUID) -> list[str]:
    rows = db.scalars(
        select(OrderItem.product_id)
        .join(ShopOrder, ShopOrder.id == OrderItem.shop_order_id)
        .join(Order, Order.id == ShopOrder.order_id)
        .where(Order.user_id == user_id, ShopOrder.status == "DELIVERED")
        .distinct()
    ).all()
    return [str(product_id) for product_id in rows]


def recommend_for_user(
    db: Session,
    user_id: UUID,
    *,
    exclude_product_ids: list[UUID],
    limit: int,
    gateway: MlopsClient | None = None,
) -> dict[str, Any]:
    seed_ids = delivered_product_history(db, user_id)
    if not seed_ids:
        return {"model_version": None, "strategy": "no_purchase_history", "items": []}

    exclusions = list(dict.fromkeys(seed_ids + [str(product_id) for product_id in exclude_product_ids]))
    try:
        result = (gateway or MlopsClient()).recommend(seed_ids, exclusions, min(limit * 3, 100))
    except MlopsError as exc:
        raise RecommendationUnavailable from exc

    candidate_ids = []
    seen = set(exclusions)
    for item in result.get("items", []):
        product_id = _parse_uuid(item.get("product_id"))
        if product_id is None or str(product_id) in seen:
            continue
        seen.add(str(product_id))
        candidate_ids.append(product_id)

    hydrated = catalog_repository.recommendation_products(db, candidate_ids)
    output = []
    for item in result.get("items", []):
        product_id = _parse_uuid(item.get("product_id"))
        if product_id is None or str(product_id) in exclusions or product_id not in hydrated:
            continue
        product = hydrated[product_id]
        if not _has_current_stock(product):
            continue
        output.append({
            "product_id": product_id,
            "score": item.get("score", 0.0),
            "reasons": item.get("reasons", []),
            "product": _serialize_product(product),
        })
        if len(output) >= limit:
            break
    return {
        "model_version": result.get("model_version"),
        "strategy": result.get("strategy", "hybrid"),
        "items": output,
    }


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
