from uuid import UUID
from fastapi import APIRouter
from sqlalchemy import select
from app.api.deps import DB, CurrentUser
from app.core.errors import not_found
from app.modules.carts import service, schemas
from app.modules.carts.models import Cart, CartItem

router = APIRouter(prefix="/cart", tags=["Cart"])


@router.get("", response_model=schemas.CartRead)
def get_cart(db: DB, user: CurrentUser):
    return service.view_cart(db, user)


@router.post("/items", status_code=201)
def add_cart_item(payload: schemas.AddCartItem, db: DB, user: CurrentUser):
    item = service.add_item(db, user, payload.variant_id, payload.quantity)
    return {"id": str(item.id), "quantity": item.quantity}


@router.patch("/items/{item_id}")
def update_cart_item(item_id: UUID, payload: schemas.UpdateCartItem, db: DB, user: CurrentUser):
    cart_id = db.scalar(select(Cart.id).where(Cart.user_id == user.id).with_for_update())
    if not cart_id:
        raise not_found("Cart item")
    item = db.scalar(select(CartItem).where(CartItem.id == item_id, CartItem.cart_id == cart_id))
    if not item:
        raise not_found("Cart item")
    item.quantity = payload.quantity
    db.commit()
    return {"id": str(item.id), "quantity": item.quantity}


@router.delete("/items/{item_id}", status_code=204)
def delete_cart_item(item_id: UUID, db: DB, user: CurrentUser):
    cart_id = db.scalar(select(Cart.id).where(Cart.user_id == user.id).with_for_update())
    if not cart_id:
        raise not_found("Cart item")
    item = db.scalar(select(CartItem).where(CartItem.id == item_id, CartItem.cart_id == cart_id))
    if not item:
        raise not_found("Cart item")
    db.delete(item)
    db.commit()
