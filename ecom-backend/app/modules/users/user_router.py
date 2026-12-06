from uuid import UUID
from fastapi import APIRouter, Response, status
from fastapi.responses import Response as FastAPIResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.api.deps import DB, CurrentUser
from app.core.errors import conflict, not_found
from app.modules.auth import auth_schemas, auth_service
from app.modules.auth.auth_router import _clear_refresh_cookie
from app.modules.users.user_models import Address, FollowedShop, User, Wishlist
from app.modules.users.user_schemas import (
    AddressCreate,
    AddressRead,
    DeleteAccountRequest,
    ProfileUpdate,
)
from app.modules.catalog.models import Product
from app.modules.sellers.seller_models import Shop

router = APIRouter(prefix="/users/me", tags=["Customer"])


@router.patch("", response_model=auth_schemas.UserResponse)
def update_profile(payload: ProfileUpdate, db: DB, user: CurrentUser):
    if payload.phone is not None:
        existing = db.scalar(
            select(User.id).where(User.phone == payload.phone, User.id != user.id).limit(1)
        )
        if existing is not None:
            raise conflict("Phone number already in use")
    user.full_name = payload.full_name
    user.phone = payload.phone
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise conflict("Phone number already in use") from exc
    db.refresh(user)
    return auth_schemas.UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        avatar_url=user.avatar_url,
        status=user.status,
        roles=auth_service.get_user_roles(db, user.id),
    )


@router.post(
    "/delete",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=FastAPIResponse,
)
def delete_my_account(
    payload: DeleteAccountRequest,
    db: DB,
    user: CurrentUser,
    response: Response,
):
    auth_service.delete_account(db, user, payload.current_password, payload.confirmation)
    _clear_refresh_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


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
