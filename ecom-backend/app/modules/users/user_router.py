from uuid import UUID
from fastapi import APIRouter, status
from sqlalchemy import select
from app.api.deps import DB, CurrentUser
from app.core.errors import not_found
from app.modules.users.user_models import Address, FollowedShop, Wishlist
from app.modules.users.user_schemas import AddressCreate, AddressRead
from app.modules.catalog.models import Product
from app.modules.sellers.seller_models import Shop

router = APIRouter(prefix="/users/me", tags=["Customer"])


@router.get("/addresses", response_model=list[AddressRead])
def addresses(db: DB, user: CurrentUser):
    return db.scalars(select(Address).where(Address.user_id == user.id).order_by(Address.created_at.desc())).all()


@router.post("/addresses", response_model=AddressRead, status_code=201)
def add_address(payload: AddressCreate, db: DB, user: CurrentUser):
    if payload.is_default:
        for address in db.scalars(select(Address).where(Address.user_id == user.id)).all():
            address.is_default = False
        db.flush()
    record = Address(user_id=user.id, **payload.model_dump())
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.delete("/addresses/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_address(address_id: UUID, db: DB, user: CurrentUser):
    address = db.scalar(select(Address).where(Address.id == address_id, Address.user_id == user.id))
    if not address:
        raise not_found("Address")
    db.delete(address)
    db.commit()


@router.get("/wishlists", response_model=list[UUID])
def wishlist(db: DB, user: CurrentUser):
    return db.scalars(select(Wishlist.product_id).where(Wishlist.user_id == user.id)).all()


@router.post("/wishlists/{product_id}", status_code=204)
def add_wishlist(product_id: UUID, db: DB, user: CurrentUser):
    product = db.get(Product, product_id)
    if not product or product.status != "approved":
        raise not_found("Product")
    if not db.get(Wishlist, (user.id, product_id)):
        db.add(Wishlist(user_id=user.id, product_id=product_id))
        db.commit()


@router.delete("/wishlists/{product_id}", status_code=204)
def remove_wishlist(product_id: UUID, db: DB, user: CurrentUser):
    record = db.get(Wishlist, (user.id, product_id))
    if record:
        db.delete(record)
        db.commit()


@router.post("/followed-shops/{shop_id}", status_code=204)
def follow(shop_id: UUID, db: DB, user: CurrentUser):
    shop = db.get(Shop, shop_id)
    if not shop or shop.status != "active":
        raise not_found("Shop")
    if not db.get(FollowedShop, (user.id, shop_id)):
        db.add(FollowedShop(user_id=user.id, shop_id=shop_id))
        db.commit()


@router.get("/followed-shops", response_model=list[UUID])
def followed_shops(db: DB, user: CurrentUser):
    return db.scalars(select(FollowedShop.shop_id).where(FollowedShop.user_id == user.id)).all()


@router.delete("/followed-shops/{shop_id}", status_code=204)
def unfollow(shop_id: UUID, db: DB, user: CurrentUser):
    record = db.get(FollowedShop, (user.id, shop_id))
    if record:
        db.delete(record)
        db.commit()
