from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.catalog.models import Category, Product, ProductImage, ProductVariant
from app.modules.catalog.schemas import PublicProductRead, VariantRead
from app.modules.inventory.models import Inventory
from app.modules.sellers.seller_models import Shop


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
        escaped_search = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        conditions.append(Product.name.ilike(f"%{escaped_search}%", escape="\\"))
    return conditions


def _public_variant_query(product_ids: list[UUID] | None = None):
    query = (
        select(ProductVariant, func.coalesce(Inventory.quantity_on_hand - Inventory.quantity_reserved, 0))
        .outerjoin(Inventory, Inventory.variant_id == ProductVariant.id)
        .where(ProductVariant.is_active.is_(True))
        .order_by(ProductVariant.price.asc(), ProductVariant.sku.asc(), ProductVariant.id.asc())
    )
    if product_ids is not None:
        query = query.where(ProductVariant.product_id.in_(product_ids))
    return query


def public_products(db: Session, category_id: UUID | None, search: str | None, page: int, page_size: int):
    conditions = _public_product_conditions(category_id, search)
    eligible_products = (
        select(Product.id.label("product_id"))
        .join(Shop, Shop.id == Product.shop_id)
        .join(ProductVariant, ProductVariant.product_id == Product.id)
        .join(Category, Category.id == Product.category_id)
        .outerjoin(Inventory, Inventory.variant_id == ProductVariant.id)
        .where(*conditions)
        .distinct()
        .subquery()
    )
    total = db.scalar(select(func.count()).select_from(eligible_products)) or 0

    ranked_variants = (
        select(
            Product.id.label("product_id"),
            ProductVariant.id.label("variant_id"),
            func.row_number().over(
                partition_by=Product.id,
                order_by=(ProductVariant.price.asc(), ProductVariant.sku.asc(), ProductVariant.id.asc()),
            ).label("variant_rank"),
        )
        .join(Shop, Shop.id == Product.shop_id)
        .join(ProductVariant, ProductVariant.product_id == Product.id)
        .join(Category, Category.id == Product.category_id)
        .outerjoin(Inventory, Inventory.variant_id == ProductVariant.id)
        .where(*conditions)
        .subquery()
    )
    product_page = (
        select(Product.id)
        .join(ranked_variants, (ranked_variants.c.product_id == Product.id) & (ranked_variants.c.variant_rank == 1))
        .order_by(Product.created_at.desc(), Product.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .subquery()
    )
    products = db.execute(
        select(Product, Shop.name)
        .join(product_page, product_page.c.id == Product.id)
        .join(Shop, Shop.id == Product.shop_id)
        .order_by(Product.created_at.desc(), Product.id.desc())
    ).all()
    ids = [product.id for product, _ in products]
    variants_by_product: dict[UUID, list[VariantRead]] = {product_id: [] for product_id in ids}
    if ids:
        for variant, available in db.execute(_public_variant_query(ids)).all():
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
    for product, shop_name in products:
        variants = variants_by_product[product.id]
        available_variants = [variant for variant in variants if variant.available_quantity > 0]
        listing_variant = available_variants[0] if available_variants else (variants[0] if variants else None)
        if listing_variant is None:
            continue
        items.append(PublicProductRead(
            id=product.id, shop_id=product.shop_id, shop_name=shop_name,
            name=product.name, slug=product.slug, category_id=product.category_id,
            min_price=min(variant.price for variant in variants),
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


def public_variants(db: Session, product_id: UUID):
    return [
        VariantRead.model_validate(variant).model_copy(update={"available_quantity": available})
        for variant, available in db.execute(_public_variant_query([product_id])).all()
    ]
