"""Read-only, PII-free projections of delivered commerce data for recommendations."""

import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.catalog.models import Brand, Category, Product, ProductVariant
from app.modules.inventory.models import Inventory
from app.modules.orders.models import Order, OrderItem, ShopOrder
from app.modules.sellers.seller_models import Shop


def count_delivered_rows(db: Session, cutoff: datetime) -> int:
    return db.scalar(
        select(func.count(OrderItem.id))
        .join(ShopOrder, ShopOrder.id == OrderItem.shop_order_id)
        .join(Order, Order.id == ShopOrder.order_id)
        .where(ShopOrder.status == "DELIVERED", Order.created_at >= cutoff)
    ) or 0


def count_catalog_rows(db: Session) -> int:
    return db.scalar(
        select(func.count(Product.id))
        .join(Category, Category.id == Product.category_id)
        .join(Shop, Shop.id == Product.shop_id)
    ) or 0


def purchase_rows_page(
    db: Session,
    *,
    cutoff: datetime,
    after: tuple[datetime, UUID, UUID] | None,
    page_size: int,
) -> list[dict[str, Any]]:
    query = (
        select(
            Order.created_at.label("purchased_at"),
            Order.id.label("order_id"),
            Order.user_id.label("user_id"),
            OrderItem.id.label("line_id"),
            OrderItem.product_id.label("product_id"),
            OrderItem.quantity.label("quantity"),
        )
        .join(ShopOrder, ShopOrder.order_id == Order.id)
        .join(OrderItem, OrderItem.shop_order_id == ShopOrder.id)
        .where(ShopOrder.status == "DELIVERED", Order.created_at >= cutoff)
    )
    if after is not None:
        created_at, order_id, item_id = after
        query = query.where(
            (Order.created_at > created_at)
            | ((Order.created_at == created_at) & (Order.id > order_id))
            | ((Order.created_at == created_at) & (Order.id == order_id) & (OrderItem.id > item_id))
        )
    query = query.order_by(Order.created_at, Order.id, OrderItem.id).limit(page_size)
    return [
        {
            "purchased_at": _iso(row.purchased_at),
            "order_id": str(row.order_id),
            "user_id": str(row.user_id),
            "line_id": row.line_id,
            "product_id": str(row.product_id),
            "quantity": row.quantity,
        }
        for row in db.execute(query).all()
    ]


def catalog_rows_page(
    db: Session, *, after_product_id: UUID | None, page_size: int,
) -> list[dict[str, Any]]:
    variant_availability = (
        select(
            ProductVariant.product_id.label("product_id"),
            func.count(ProductVariant.id).label("active_variant_count"),
            func.sum(func.coalesce(Inventory.quantity_on_hand - Inventory.quantity_reserved, 0)).label(
                "available_stock"
            ),
        )
        .outerjoin(Inventory, Inventory.variant_id == ProductVariant.id)
        .where(ProductVariant.is_active.is_(True))
        .group_by(ProductVariant.product_id)
        .subquery()
    )
    query = (
        select(
            Product.id,
            Product.status.label("product_status"),
            Product.name,
            Product.description,
            Product.category_id,
            Category.name.label("category_name"),
            Brand.id.label("brand_id"),
            Brand.name.label("brand_name"),
            Shop.status.label("shop_status"),
            variant_availability.c.active_variant_count,
            variant_availability.c.available_stock,
        )
        .join(Category, Category.id == Product.category_id)
        .join(Shop, Shop.id == Product.shop_id)
        .outerjoin(Brand, Brand.id == Product.brand_id)
        .outerjoin(variant_availability, variant_availability.c.product_id == Product.id)
    )
    if after_product_id is not None:
        query = query.where(Product.id > after_product_id)
    query = query.order_by(Product.id).limit(page_size)
    rows = db.execute(query).all()
    rows_by_product = {row.id: row for row in rows}
    product_ids = list(rows_by_product)
    category_paths = _category_paths(db, {row.category_id: row.category_name for row in rows})
    variant_attributes = _variant_attributes(db, product_ids)
    return [
        {
            "product_id": str(rows_by_product[product_id].id),
            "name": rows_by_product[product_id].name,
            "description": rows_by_product[product_id].description,
            "category_id": str(rows_by_product[product_id].category_id),
            "category_path": category_paths.get(
                rows_by_product[product_id].category_id,
                [rows_by_product[product_id].category_name],
            ),
            "brand_id": str(rows_by_product[product_id].brand_id)
            if rows_by_product[product_id].brand_id else None,
            "brand_name": rows_by_product[product_id].brand_name,
            "attributes": variant_attributes.get(product_id, {}),
            "product_status": rows_by_product[product_id].product_status,
            "shop_status": rows_by_product[product_id].shop_status,
            "variant_status": bool(rows_by_product[product_id].active_variant_count),
            "available_stock": int(rows_by_product[product_id].available_stock or 0),
        }
        for product_id in product_ids
    ]


def _variant_attributes(db: Session, product_ids: list[UUID]) -> dict[UUID, dict[str, Any]]:
    if not product_ids:
        return {}
    rows = db.execute(
        select(ProductVariant.product_id, ProductVariant.attributes)
        .where(ProductVariant.product_id.in_(product_ids), ProductVariant.is_active.is_(True))
        .order_by(ProductVariant.product_id, ProductVariant.id)
    ).all()
    values_by_product: dict[UUID, dict[str, set[str]]] = {}
    original_values: dict[tuple[UUID, str, str], Any] = {}
    for product_id, attributes in rows:
        for key, value in (attributes or {}).items():
            normalized_key = str(key)
            serialized = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            values_by_product.setdefault(product_id, {}).setdefault(normalized_key, set()).add(serialized)
            original_values[(product_id, normalized_key, serialized)] = value
    return {
        product_id: {
            key: original_values[(product_id, key, next(iter(values)))]
            for key, values in attributes.items()
            if len(values) == 1
        }
        for product_id, attributes in values_by_product.items()
    }


def _category_paths(db: Session, category_names: dict[UUID, str]) -> dict[UUID, list[str]]:
    nodes: dict[UUID, tuple[UUID | None, str]] = {}
    pending = set(category_names)
    while pending:
        rows = db.execute(
            select(Category.id, Category.parent_id, Category.name).where(Category.id.in_(pending))
        ).all()
        pending = set()
        for category_id, parent_id, name in rows:
            nodes[category_id] = (parent_id, name)
            if parent_id is not None and parent_id not in nodes:
                pending.add(parent_id)

    paths = {}
    for category_id in category_names:
        names = []
        current = category_id
        visited = set()
        while current in nodes and current not in visited:
            visited.add(current)
            parent_id, name = nodes[current]
            names.append(name)
            current = parent_id
        paths[category_id] = list(reversed(names))
    return paths


def _iso(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
