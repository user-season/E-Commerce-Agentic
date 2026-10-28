from uuid import UUID
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.modules.catalog.models import Product, ProductImage, ProductVariant
from app.modules.sellers.models import Shop
from app.modules.catalog.schemas import PublicProductRead


def public_products(db: Session, category_id: UUID | None, search: str | None, page: int, page_size: int):
    # Fetch products with one aggregated price query, avoiding one SQL query per SKU.
    query = (
        select(Product, Shop.name, func.min(ProductVariant.price).label("min_price"))
        .join(Shop, Shop.id == Product.shop_id)
        .join(ProductVariant, ProductVariant.product_id == Product.id)
        .where(
            Product.status == "approved", Shop.status == "active",
            Shop.is_on_vacation.is_(False), ProductVariant.is_active.is_(True)
        )
    )
    if category_id:
        query = query.where(Product.category_id == category_id)
    if search:
        escaped_search = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        query = query.where(Product.name.ilike(f"%{escaped_search}%", escape="\\"))
    query = (query.group_by(Product.id, Shop.name)
             .order_by(Product.created_at.desc()).offset((page - 1) * page_size).limit(page_size))
    rows = db.execute(query).all()
    ids = [product.id for product, _, _ in rows]
    thumbnails = {}
    if ids:
        images = db.scalars(
            select(ProductImage).where(ProductImage.product_id.in_(ids))
            .order_by(ProductImage.sort_order.asc(), ProductImage.id.asc())
        ).all()
        for image in images:
            thumbnails.setdefault(image.product_id, image.url)
    return [PublicProductRead(
        id=product.id, shop_id=product.shop_id, shop_name=shop_name,
        name=product.name, slug=product.slug, category_id=product.category_id,
        min_price=price, thumbnail_url=thumbnails.get(product.id),
    ) for product, shop_name, price in rows]
