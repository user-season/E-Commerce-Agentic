from collections.abc import Sequence
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.modules.catalog.models import Brand, Category, Product, ProductImage, ProductVariant
from app.modules.catalog.schemas import PublicProductRead, VariantRead
from app.modules.inventory.models import Inventory
from app.modules.orders.models import OrderItem, ShopOrder
from app.modules.reviews.models import ProductReview
from app.modules.sellers.seller_models import Shop


def _search_token_condition(search: str):
    tokens = [token for token in search.strip().split() if token]
    if not tokens:
        return None
    token_clauses = []
    for token in tokens[:8]:
        escaped = token.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        token_clauses.append(
            or_(
                Product.name.ilike(pattern, escape="\\"),
                Product.description.ilike(pattern, escape="\\"),
                Brand.name.ilike(pattern, escape="\\"),
                Category.name.ilike(pattern, escape="\\"),
            )
        )
    return and_(*token_clauses)


def _public_product_conditions(category_id: UUID | None, search: str | None):
    conditions = [
        Product.status == "approved",
        Category.is_active.is_(True),
        Shop.status == "active",
        Shop.is_on_vacation.is_(False),
        ProductVariant.is_active.is_(True),
    ]
    if category_id:
        conditions.append(Product.category_id == category_id)
    if search:
        search_clause = _search_token_condition(search)
        if search_clause is not None:
            conditions.append(search_clause)
    return conditions


def _public_variant_query(
    product_ids: list[UUID] | None = None,
    brand: str | None = None,
    attributes: dict[str, str] | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    in_stock: bool | None = None,
):
    available_quantity = func.coalesce(Inventory.quantity_on_hand - Inventory.quantity_reserved, 0)
    query = (
        select(ProductVariant, available_quantity)
        .outerjoin(Inventory, Inventory.variant_id == ProductVariant.id)
        .where(ProductVariant.is_active.is_(True))
        .order_by(ProductVariant.price.asc(), ProductVariant.sku.asc(), ProductVariant.id.asc())
    )
    if product_ids is not None:
        query = query.where(ProductVariant.product_id.in_(product_ids))
    if brand is not None:
        query = query.join(Product, Product.id == ProductVariant.product_id).outerjoin(
            Brand, Brand.id == Product.brand_id
        ).where(func.lower(func.trim(Brand.name)) == brand.strip().lower())
    for key, value in (attributes or {}).items():
        query = query.where(
            func.lower(func.trim(ProductVariant.attributes[key].as_string())) == value.strip().lower()
        )
    if min_price is not None:
        query = query.where(ProductVariant.price >= min_price)
    if max_price is not None:
        query = query.where(ProductVariant.price <= max_price)
    if in_stock is True:
        query = query.where(available_quantity > 0)
    elif in_stock is False:
        query = query.where(available_quantity <= 0)
    return query


def public_product_stats(db: Session, product_id: UUID) -> tuple[float, int, int]:
    average_rating, review_count = db.execute(
        select(
            func.coalesce(func.avg(ProductReview.rating), 0),
            func.count(ProductReview.id),
        ).where(
            ProductReview.product_id == product_id,
            ProductReview.status == "visible",
        )
    ).one()
    sold_count = db.scalar(
        select(func.coalesce(func.sum(OrderItem.quantity), 0))
        .join(ShopOrder, ShopOrder.id == OrderItem.shop_order_id)
        .where(OrderItem.product_id == product_id, ShopOrder.status == "DELIVERED")
    ) or 0
    return float(average_rating), int(review_count), int(sold_count)


def public_shop_stats(db: Session, shop_id: UUID) -> tuple[int, float, int]:
    product_count = db.scalar(
        select(func.count(Product.id))
        .join(Category, Category.id == Product.category_id)
        .where(
            Product.shop_id == shop_id,
            Product.status == "approved",
            Category.is_active.is_(True),
        )
    ) or 0
    average_rating, review_count = db.execute(
        select(
            func.coalesce(func.avg(ProductReview.rating), 0),
            func.count(ProductReview.id),
        )
        .join(Product, Product.id == ProductReview.product_id)
        .where(
            Product.shop_id == shop_id,
            ProductReview.status == "visible",
        )
    ).one()
    return int(product_count), float(average_rating), int(review_count)


def category_path_names(db: Session, category: Category) -> list[str]:
    names: list[str] = [category.name]
    visited = {category.id}
    parent_id = category.parent_id
    while parent_id is not None and parent_id not in visited and len(names) < 10:
        parent = db.get(Category, parent_id)
        if parent is None:
            break
        visited.add(parent.id)
        names.append(parent.name)
        parent_id = parent.parent_id
    names.reverse()
    return names


def public_shop_ids(
    db: Session, *, product_search: str | None = None, category_id: UUID | None = None,
    brand: str | None = None, min_price: Decimal | None = None,
    max_price: Decimal | None = None, min_rating: Decimal | None = None,
    min_sold: int | None = None, in_stock: bool | None = None,
    attributes: dict[str, str] | None = None,
) -> list[UUID]:
    available_quantity = func.coalesce(Inventory.quantity_on_hand - Inventory.quantity_reserved, 0)
    rating_stats = (
        select(
            ProductReview.product_id.label("product_id"),
            func.avg(ProductReview.rating).label("average_rating"),
        )
        .where(ProductReview.status == "visible")
        .group_by(ProductReview.product_id)
        .subquery()
    )
    sales_stats = (
        select(
            OrderItem.product_id.label("product_id"),
            func.sum(OrderItem.quantity).label("sold_count"),
        )
        .join(ShopOrder, ShopOrder.id == OrderItem.shop_order_id)
        .where(ShopOrder.status == "DELIVERED")
        .group_by(OrderItem.product_id)
        .subquery()
    )
    query = (
        select(Shop.id)
        .join(Product, Product.shop_id == Shop.id)
        .join(Category, Category.id == Product.category_id)
        .join(ProductVariant, ProductVariant.product_id == Product.id)
        .outerjoin(Brand, Brand.id == Product.brand_id)
        .outerjoin(Inventory, Inventory.variant_id == ProductVariant.id)
        .outerjoin(rating_stats, rating_stats.c.product_id == Product.id)
        .outerjoin(sales_stats, sales_stats.c.product_id == Product.id)
        .where(
            Shop.status == "active",
            Shop.is_on_vacation.is_(False),
            Product.status == "approved",
            Category.is_active.is_(True),
            ProductVariant.is_active.is_(True),
        )
    )
    if product_search:
        search_clause = _search_token_condition(product_search)
        if search_clause is not None:
            query = query.where(search_clause)
    if category_id is not None:
        query = query.where(Product.category_id == category_id)
    if brand is not None:
        query = query.where(func.lower(func.trim(Brand.name)) == brand.strip().lower())
    if min_price is not None:
        query = query.where(ProductVariant.price >= min_price)
    if max_price is not None:
        query = query.where(ProductVariant.price <= max_price)
    for key, value in (attributes or {}).items():
        query = query.where(
            func.lower(func.trim(ProductVariant.attributes[key].as_string())) == value.strip().lower()
        )
    if in_stock is True:
        query = query.where(available_quantity > 0)
    elif in_stock is False:
        query = query.where(available_quantity <= 0)
    if min_rating is not None:
        query = query.where(func.coalesce(rating_stats.c.average_rating, 0) >= min_rating)
    if min_sold is not None:
        query = query.where(func.coalesce(sales_stats.c.sold_count, 0) >= min_sold)
    return list(db.scalars(query.distinct()).all())


def public_products(
    db: Session, category_id: UUID | None, search: str | None, page: int, page_size: int,
    sort: str = "newest", min_price: Decimal | None = None, max_price: Decimal | None = None,
    min_rating: Decimal | None = None, min_sold: int | None = None,
    brand: str | None = None, attributes: dict[str, str] | None = None,
    in_stock: bool | None = None, shop_id: UUID | None = None,
    *,
    product_ids: Sequence[UUID] | None = None,
):
    if product_ids is not None and not product_ids:
        return {"items": [], "page": page, "page_size": page_size, "total": 0, "total_pages": 0}
    conditions = _public_product_conditions(category_id, search)
    if product_ids is not None:
        conditions.append(Product.id.in_(list(product_ids)))
    if shop_id is not None:
        conditions.append(Product.shop_id == shop_id)
    variant_filtering = brand is not None or bool(attributes) or in_stock is not None
    if brand is not None:
        conditions.append(func.lower(func.trim(Brand.name)) == brand.strip().lower())
    if attributes:
        conditions.extend(
            func.lower(func.trim(ProductVariant.attributes[key].as_string())) == value.strip().lower()
            for key, value in attributes.items()
        )
    available_quantity = func.coalesce(Inventory.quantity_on_hand - Inventory.quantity_reserved, 0)
    if in_stock is True:
        conditions.append(available_quantity > 0)
    elif in_stock is False:
        conditions.append(available_quantity <= 0)
    if variant_filtering:
        if min_price is not None:
            conditions.append(ProductVariant.price >= min_price)
        if max_price is not None:
            conditions.append(ProductVariant.price <= max_price)
    rating_stats = (
        select(
            ProductReview.product_id.label("product_id"),
            func.avg(ProductReview.rating).label("average_rating"),
            func.count(ProductReview.id).label("review_count"),
        )
        .where(ProductReview.status == "visible")
        .group_by(ProductReview.product_id)
        .subquery()
    )
    sales_stats = (
        select(
            OrderItem.product_id.label("product_id"),
            func.coalesce(func.sum(OrderItem.quantity), 0).label("sold_count"),
        )
        .join(ShopOrder, ShopOrder.id == OrderItem.shop_order_id)
        .where(ShopOrder.status == "DELIVERED")
        .group_by(OrderItem.product_id)
        .subquery()
    )
    ranked_variants = (
        select(
            Product.id.label("product_id"),
            ProductVariant.id.label("variant_id"),
            ProductVariant.price.label("min_price"),
            func.coalesce(rating_stats.c.average_rating, 0).label("average_rating"),
            func.coalesce(rating_stats.c.review_count, 0).label("review_count"),
            func.coalesce(sales_stats.c.sold_count, 0).label("sold_count"),
            func.row_number().over(
                partition_by=Product.id,
                order_by=(ProductVariant.price.asc(), ProductVariant.sku.asc(), ProductVariant.id.asc()),
            ).label("variant_rank"),
        )
        .join(Shop, Shop.id == Product.shop_id)
        .join(ProductVariant, ProductVariant.product_id == Product.id)
        .join(Category, Category.id == Product.category_id)
        .outerjoin(Brand, Brand.id == Product.brand_id)
        .outerjoin(Inventory, Inventory.variant_id == ProductVariant.id)
        .outerjoin(rating_stats, rating_stats.c.product_id == Product.id)
        .outerjoin(sales_stats, sales_stats.c.product_id == Product.id)
        .where(*conditions)
        .subquery()
    )
    eligible_priced_products = (
        select(
            ranked_variants.c.product_id,
            ranked_variants.c.min_price,
            ranked_variants.c.average_rating,
            ranked_variants.c.review_count,
            ranked_variants.c.sold_count,
        )
        .where(ranked_variants.c.variant_rank == 1)
    )
    if min_price is not None:
        eligible_priced_products = eligible_priced_products.where(ranked_variants.c.min_price >= min_price)
    if max_price is not None:
        eligible_priced_products = eligible_priced_products.where(ranked_variants.c.min_price <= max_price)
    if min_rating is not None:
        eligible_priced_products = eligible_priced_products.where(ranked_variants.c.average_rating >= min_rating)
    if min_sold is not None:
        eligible_priced_products = eligible_priced_products.where(ranked_variants.c.sold_count >= min_sold)
    eligible_priced_products = eligible_priced_products.subquery()
    total = db.scalar(select(func.count()).select_from(eligible_priced_products)) or 0

    product_order = {
        "price_asc": (eligible_priced_products.c.min_price.asc(), Product.id.asc()),
        "price_desc": (eligible_priced_products.c.min_price.desc(), Product.id.asc()),
        "best_selling": (
            eligible_priced_products.c.sold_count.desc(),
            eligible_priced_products.c.average_rating.desc(),
            Product.id.asc(),
        ),
        "top_rated": (
            eligible_priced_products.c.average_rating.desc(),
            eligible_priced_products.c.review_count.desc(),
            eligible_priced_products.c.sold_count.desc(),
            Product.id.asc(),
        ),
    }.get(sort, (Product.created_at.desc(), Product.id.desc()))
    product_page = (
        select(Product.id)
        .join(eligible_priced_products, eligible_priced_products.c.product_id == Product.id)
        .order_by(*product_order)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .subquery()
    )
    products = db.execute(
        select(Product, Shop.name, eligible_priced_products.c.average_rating,
               eligible_priced_products.c.review_count, eligible_priced_products.c.sold_count)
        .join(product_page, product_page.c.id == Product.id)
        .join(Shop, Shop.id == Product.shop_id)
        .join(eligible_priced_products, eligible_priced_products.c.product_id == Product.id)
        .order_by(*product_order)
    ).all()
    ids = [product.id for product, _, _, _, _ in products]
    variants_by_product: dict[UUID, list[VariantRead]] = {product_id: [] for product_id in ids}
    if ids:
        variant_query = _public_variant_query(ids)
        if variant_filtering:
            variant_query = _public_variant_query(
                ids, brand, attributes, min_price, max_price, in_stock
            )
        for variant, available in db.execute(variant_query).all():
            variants_by_product[variant.product_id].append(
                VariantRead.model_validate(variant).model_copy(update={"available_quantity": available})
            )

    thumbnails: dict[UUID, str] = {}
    if ids:
        images = db.execute(
            select(ProductImage.product_id, ProductImage.url)
            .where(ProductImage.product_id.in_(ids))
            .order_by(ProductImage.sort_order.asc(), ProductImage.id.asc())
        ).all()
        for product_id, url in images:
            thumbnails.setdefault(product_id, url)

    items = []
    for product, shop_name, average_rating, review_count, sold_count in products:
        variants = variants_by_product[product.id]
        available_variants = [variant for variant in variants if variant.available_quantity > 0]
        listing_variant = available_variants[0] if available_variants else (variants[0] if variants else None)
        if listing_variant is None:
            continue
        items.append(PublicProductRead(
            id=product.id, shop_id=product.shop_id, shop_name=shop_name,
            name=product.name, slug=product.slug, category_id=product.category_id,
            min_price=min(variant.price for variant in variants),
            average_rating=average_rating,
            review_count=review_count,
            sold_count=sold_count,
            thumbnail_url=thumbnails.get(product.id),
            selected_variant=listing_variant,
            created_at=product.created_at.isoformat() if product.created_at else None,
        ))

    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": (total + page_size - 1) // page_size,
    }


def recommendation_products(db: Session, product_ids: list[UUID]) -> dict[UUID, dict[str, Any]]:
    if not product_ids:
        return {}
    unique_ids = list(dict.fromkeys(product_ids))
    rating_stats = (
        select(
            ProductReview.product_id.label("product_id"),
            func.avg(ProductReview.rating).label("average_rating"),
            func.count(ProductReview.id).label("review_count"),
        )
        .where(ProductReview.status == "visible")
        .group_by(ProductReview.product_id)
        .subquery()
    )
    sold_stats = (
        select(
            OrderItem.product_id.label("product_id"),
            func.sum(OrderItem.quantity).label("sold_count"),
        )
        .join(ShopOrder, ShopOrder.id == OrderItem.shop_order_id)
        .where(
            ShopOrder.status == "DELIVERED",
            OrderItem.product_id.in_(unique_ids),
        )
        .group_by(OrderItem.product_id)
        .subquery()
    )
    rows = db.execute(
        select(
            Product,
            Shop.name.label("shop_name"),
            Brand.name.label("brand_name"),
            func.coalesce(rating_stats.c.average_rating, 0).label("average_rating"),
            func.coalesce(rating_stats.c.review_count, 0).label("review_count"),
            func.coalesce(sold_stats.c.sold_count, 0).label("sold_count"),
        )
        .join(Shop, Shop.id == Product.shop_id)
        .join(Category, Category.id == Product.category_id)
        .outerjoin(Brand, Brand.id == Product.brand_id)
        .outerjoin(rating_stats, rating_stats.c.product_id == Product.id)
        .outerjoin(sold_stats, sold_stats.c.product_id == Product.id)
        .where(
            Product.id.in_(unique_ids),
            Product.status == "approved",
            Category.is_active.is_(True),
            Shop.status == "active",
            Shop.is_on_vacation.is_(False),
        )
        .order_by(Product.id)
    ).all()
    ids = [row.Product.id for row in rows]
    variants_by_product: dict[UUID, list[VariantRead]] = {product_id: [] for product_id in ids}
    if ids:
        for variant, available in db.execute(_public_variant_query(ids)).all():
            variants_by_product[variant.product_id].append(
                VariantRead.model_validate(variant).model_copy(update={"available_quantity": available})
            )
    thumbnails: dict[UUID, str] = {}
    if ids:
        for product_id, url in db.execute(
            select(ProductImage.product_id, ProductImage.url)
            .where(ProductImage.product_id.in_(ids))
            .order_by(ProductImage.sort_order, ProductImage.id)
        ).all():
            thumbnails.setdefault(product_id, url)

    result: dict[UUID, dict[str, Any]] = {}
    for row in rows:
        product = row.Product
        variants = variants_by_product[product.id]
        if not variants:
            continue
        in_stock = [variant for variant in variants if variant.available_quantity > 0]
        selected_variant = in_stock[0] if in_stock else variants[0]
        result[product.id] = {
            "id": product.id,
            "shop_id": product.shop_id,
            "shop_name": row.shop_name,
            "name": product.name,
            "slug": product.slug,
            "category_id": product.category_id,
            "brand_id": product.brand_id,
            "brand_name": row.brand_name,
            "description": product.description,
            "min_price": min(variant.price for variant in variants),
            "average_rating": float(row.average_rating),
            "review_count": int(row.review_count),
            "sold_count": int(row.sold_count),
            "thumbnail_url": thumbnails.get(product.id),
            "selected_variant": selected_variant,
            "created_at": product.created_at.isoformat() if product.created_at else None,
        }
    return result


def popular_product_ids(
    db: Session, *, exclude_product_ids: list[UUID], limit: int,
) -> list[UUID]:
    sold_stats = (
        select(
            OrderItem.product_id.label("product_id"),
            func.sum(OrderItem.quantity).label("sold_count"),
        )
        .join(ShopOrder, ShopOrder.id == OrderItem.shop_order_id)
        .where(ShopOrder.status == "DELIVERED")
        .group_by(OrderItem.product_id)
        .subquery()
    )
    available_quantity = func.coalesce(Inventory.quantity_on_hand - Inventory.quantity_reserved, 0)
    has_available_variant = (
        select(ProductVariant.id)
        .outerjoin(Inventory, Inventory.variant_id == ProductVariant.id)
        .where(
            ProductVariant.product_id == Product.id,
            ProductVariant.is_active.is_(True),
            available_quantity > 0,
        )
        .exists()
    )
    query = (
        select(Product.id)
        .join(sold_stats, sold_stats.c.product_id == Product.id)
        .join(Category, Category.id == Product.category_id)
        .join(Shop, Shop.id == Product.shop_id)
        .where(
            Product.status == "approved",
            Category.is_active.is_(True),
            Shop.status == "active",
            Shop.is_on_vacation.is_(False),
            has_available_variant,
        )
        .order_by(sold_stats.c.sold_count.desc(), Product.id.asc())
        .limit(limit)
    )
    if exclude_product_ids:
        query = query.where(Product.id.not_in(exclude_product_ids))
    return list(db.scalars(query).all())


def public_variants(db: Session, product_id: UUID):
    return [
        VariantRead.model_validate(variant).model_copy(update={"available_quantity": available})
        for variant, available in db.execute(_public_variant_query([product_id])).all()
    ]
