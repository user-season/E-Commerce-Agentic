"""Read-only admin queries separated from HTTP and mutation handlers."""
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import not_found
from app.modules.access.models import Role, UserRole
from app.modules.catalog.models import Brand, Category, Product, ProductImage, ProductVariant
from app.modules.orders.models import Order, ShopOrder
from app.modules.sellers.seller_models import SellerApplication, Shop
from app.modules.users.user_models import Address, User


def user_detail(db: Session, user_id: UUID):
    user = db.get(User, user_id)
    if not user:
        raise not_found("User")
    roles = db.scalars(
        select(Role.code).join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user.id).order_by(Role.code)
    ).all()
    addresses = db.scalars(
        select(Address).where(Address.user_id == user.id)
        .order_by(Address.is_default.desc(), Address.created_at.desc(), Address.id).limit(100)
    ).all()
    return {
        "id": user.id, "email": user.email, "full_name": user.full_name,
        "phone": user.phone, "status": user.status, "roles": roles,
        "created_at": user.created_at, "addresses": addresses,
        "counts": {
            "orders": db.scalar(select(func.count()).select_from(Order).where(Order.user_id == user.id)) or 0,
            "shops": db.scalar(select(func.count()).select_from(Shop).where(Shop.owner_id == user.id)) or 0,
        },
    }


def shop_detail(db: Session, shop_id: UUID):
    shop = db.get(Shop, shop_id)
    if not shop:
        raise not_found("Shop")
    owner = db.get(User, shop.owner_id)
    if not owner:
        raise not_found("Shop owner")
    return {
        "id": shop.id, "owner_id": shop.owner_id, "name": shop.name, "slug": shop.slug,
        "status": shop.status, "description": shop.description,
        "logo_url": shop.logo_url, "banner_url": shop.banner_url,
        "is_on_vacation": shop.is_on_vacation, "created_at": shop.created_at,
        "owner": owner,
        "counts": {
            "products": db.scalar(select(func.count()).select_from(Product).where(Product.shop_id == shop.id)) or 0,
            "orders": db.scalar(select(func.count()).select_from(ShopOrder).where(ShopOrder.shop_id == shop.id)) or 0,
        },
    }


def product_detail(db: Session, product_id: UUID):
    product = db.get(Product, product_id)
    if not product:
        raise not_found("Product")
    shop = db.get(Shop, product.shop_id)
    category = db.get(Category, product.category_id)
    brand = db.get(Brand, product.brand_id) if product.brand_id else None
    variants = db.scalars(
        select(ProductVariant).where(ProductVariant.product_id == product.id)
        .order_by(ProductVariant.id)
    ).all()
    images = db.scalars(
        select(ProductImage).where(ProductImage.product_id == product.id)
        .order_by(ProductImage.sort_order, ProductImage.id)
    ).all()
    return {
        "id": product.id, "shop_id": product.shop_id,
        "category_id": product.category_id, "brand_id": product.brand_id,
        "name": product.name, "slug": product.slug,
        "description": product.description, "status": product.status,
        "shop_name": shop.name if shop else "", "category_name": category.name if category else "",
        "brand_name": brand.name if brand else None, "created_at": product.created_at,
        "variants": variants, "images": images,
    }


def seller_application_detail(db: Session, application_id: UUID):
    application = db.get(SellerApplication, application_id)
    if not application:
        raise not_found("Application")
    applicant = db.get(User, application.applicant_id)
    if not applicant:
        raise not_found("Applicant")
    return {
        "id": application.id, "applicant_id": application.applicant_id,
        "shop_name": application.shop_name, "slug": application.slug,
        "business_type": application.business_type, "status": application.status,
        "reviewed_by": application.reviewed_by,
        "rejection_reason": application.rejection_reason,
        "reviewed_at": application.reviewed_at,
        "created_at": application.created_at, "updated_at": application.updated_at,
        "applicant": applicant,
    }
