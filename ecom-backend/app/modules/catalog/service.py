from datetime import datetime, timezone
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.api.deps import ensure_shop_access
from app.core.errors import conflict, not_found
from app.modules.catalog.models import Product, Category, Brand, ProductVariant, ProductModeration, ProductImage
from app.modules.catalog.schemas import (
    ImageCreate,
    ProductCreate,
    ProductRead,
    ProductUpdate,
    SellerProductDetail,
    SellerVariantRead,
    VariantCreate,
    VariantRead,
    VariantUpdate,
)
from app.modules.inventory.models import Inventory, InventoryMovement
from app.modules.users.user_models import User
from app.modules.admin.service import audit

EDITABLE_PRODUCT_STATUSES = ("draft", "rejected", "approved")


def seller_product_detail(db: Session, user: User, product_id: UUID) -> SellerProductDetail:
    product = db.get(Product, product_id)
    if not product:
        raise not_found("Product")
    ensure_shop_access(db, user, product.shop_id)

    rows = db.execute(
        select(ProductVariant, Inventory)
        .outerjoin(Inventory, Inventory.variant_id == ProductVariant.id)
        .where(ProductVariant.product_id == product.id)
        .order_by(ProductVariant.sku, ProductVariant.id)
    ).all()
    variants = []
    for variant, stock in rows:
        on_hand = stock.quantity_on_hand if stock else 0
        reserved = stock.quantity_reserved if stock else 0
        variants.append(SellerVariantRead(
            **VariantRead.model_validate(variant).model_dump(exclude={"available_quantity"}),
            quantity_on_hand=on_hand, quantity_reserved=reserved,
            available_quantity=on_hand - reserved,
        ))
    images = db.scalars(
        select(ProductImage).where(ProductImage.product_id == product.id)
        .order_by(ProductImage.sort_order, ProductImage.id)
    ).all()
    rejection_reason = None
    if product.status == "rejected":
        rejection_reason = db.scalar(
            select(ProductModeration.reason)
            .where(ProductModeration.product_id == product.id, ProductModeration.decision == "rejected")
            .order_by(ProductModeration.created_at.desc(), ProductModeration.id.desc())
            .limit(1)
        )
    return SellerProductDetail(
        **ProductRead.model_validate(product).model_dump(),
        variants=variants, images=images, rejection_reason=rejection_reason,
    )


def create_product(db: Session, user: User, data: ProductCreate) -> Product:
    shop = ensure_shop_access(db, user, data.shop_id)
    if shop.status != "active":
        raise conflict("Shop is not active")
    category = db.get(Category, data.category_id)
    if not category:
        raise not_found("Category")
    if not category.is_active:
        raise conflict("Category is not active")
    if data.brand_id and not db.get(Brand, data.brand_id):
        raise not_found("Brand")
    if db.scalar(select(Product).where(Product.shop_id == data.shop_id, Product.slug == data.slug)):
        raise conflict("Product slug already exists in shop")
    product = Product(**data.model_dump(), status="draft")
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


def _mark_remoderation_if_approved(product: Product) -> None:
    if product.status == "approved":
        product.status = "pending"


def update_product(db: Session, user: User, product_id: UUID, data: ProductUpdate) -> Product:
    product = db.get(Product, product_id)
    if not product:
        raise not_found("Product")
    ensure_shop_access(db, user, product.shop_id)
    if product.status not in EDITABLE_PRODUCT_STATUSES:
        raise conflict("Product is locked while awaiting moderation")
    changes = data.model_dump(exclude_unset=True)
    if "category_id" in changes and changes["category_id"] is not None:
        category = db.get(Category, changes["category_id"])
        if not category:
            raise not_found("Category")
        if not category.is_active:
            raise conflict("Category is not active")
    if "brand_id" in changes and changes["brand_id"] is not None:
        if not db.get(Brand, changes["brand_id"]):
            raise not_found("Brand")
    for key, value in changes.items():
        setattr(product, key, value)
    if changes:
        _mark_remoderation_if_approved(product)
    db.commit()
    db.refresh(product)
    return product


def add_variant(db: Session, user: User, product_id: UUID, data: VariantCreate) -> ProductVariant:
    product = db.get(Product, product_id)
    if not product:
        raise not_found("Product")
    ensure_shop_access(db, user, product.shop_id)
    if product.status not in EDITABLE_PRODUCT_STATUSES:
        raise conflict("Variants are locked while awaiting moderation")
    if db.scalar(select(ProductVariant).where(ProductVariant.product_id == product_id, ProductVariant.sku == data.sku)):
        raise conflict("Duplicate SKU")
    variant = ProductVariant(
        product_id=product_id, sku=data.sku, price=data.price, attributes=data.attributes
    )
    db.add(variant)
    db.flush()
    db.add(Inventory(variant_id=variant.id, quantity_on_hand=data.stock))
    if data.stock:
        db.add(InventoryMovement(variant_id=variant.id, movement_type="INITIAL", quantity_delta=data.stock))
    _mark_remoderation_if_approved(product)
    db.commit()
    db.refresh(variant)
    return variant


def update_variant(
    db: Session,
    user: User,
    product_id: UUID,
    variant_id: UUID,
    data: VariantUpdate,
) -> ProductVariant:
    product = db.get(Product, product_id)
    if not product:
        raise not_found("Product")
    ensure_shop_access(db, user, product.shop_id)
    if product.status not in EDITABLE_PRODUCT_STATUSES:
        raise conflict("Variants are locked while awaiting moderation")
    variant = db.get(ProductVariant, variant_id)
    if not variant or variant.product_id != product_id:
        raise not_found("Variant")
    changes = data.model_dump(exclude_unset=True)
    if changes.get("is_active") is False and variant.is_active:
        other_active = db.scalar(
            select(ProductVariant.id).where(
                ProductVariant.product_id == product_id,
                ProductVariant.id != variant_id,
                ProductVariant.is_active.is_(True),
            ).limit(1)
        )
        if other_active is None and product.status == "approved":
            raise conflict("Keep at least one active SKU")
    for key, value in changes.items():
        setattr(variant, key, value)
    if changes:
        _mark_remoderation_if_approved(product)
    db.commit()
    db.refresh(variant)
    return variant


def add_image(db: Session, user: User, product_id: UUID, data: ImageCreate) -> ProductImage:
    product = db.get(Product, product_id)
    if not product:
        raise not_found("Product")
    ensure_shop_access(db, user, product.shop_id)
    if product.status not in EDITABLE_PRODUCT_STATUSES:
        raise conflict("Images are locked while awaiting moderation")
    if data.variant_id:
        variant = db.get(ProductVariant, data.variant_id)
        if not variant or variant.product_id != product_id:
            raise not_found("Variant")
    image = ProductImage(
        product_id=product_id,
        variant_id=data.variant_id,
        url=str(data.url),
        sort_order=data.sort_order,
    )
    db.add(image)
    _mark_remoderation_if_approved(product)
    db.commit()
    db.refresh(image)
    return image


def delete_image(db: Session, user: User, product_id: UUID, image_id: UUID) -> None:
    product = db.get(Product, product_id)
    if not product:
        raise not_found("Product")
    ensure_shop_access(db, user, product.shop_id)
    if product.status not in EDITABLE_PRODUCT_STATUSES:
        raise conflict("Images are locked while awaiting moderation")
    image = db.get(ProductImage, image_id)
    if not image or image.product_id != product_id:
        raise not_found("Image")
    db.delete(image)
    _mark_remoderation_if_approved(product)
    db.commit()


def submit_product(db: Session, user: User, product_id: UUID) -> Product:
    product = db.get(Product, product_id)
    if not product:
        raise not_found("Product")
    ensure_shop_access(db, user, product.shop_id)
    if product.status not in ("draft", "rejected"):
        raise conflict("Product cannot be submitted in current status")
    if not db.scalar(select(ProductVariant.id).where(ProductVariant.product_id == product_id)):
        raise conflict("Add at least one SKU")
    product.status = "pending"
    db.commit()
    db.refresh(product)
    return product


def moderate(db: Session, admin: User, product_id: UUID, decision: str, reason: str | None) -> Product:
    product = db.get(Product, product_id)
    if not product:
        raise not_found("Product")
    if product.status != "pending":
        raise conflict("Only pending products may be reviewed")
    if decision == "rejected" and not reason:
        raise conflict("Reason is required when rejecting")
    product.status = decision
    if decision == "approved":
        product.published_at = datetime.now(timezone.utc)
    db.add(ProductModeration(product_id=product.id, moderator_id=admin.id, decision=decision, reason=reason))
    audit(db, admin, "product.moderated", "product", product.id, {"decision": decision, "reason": reason})
    db.commit()
    db.refresh(product)
    return product
