from uuid import UUID
from fastapi import APIRouter
from sqlalchemy import select
from app.api.deps import DB, CurrentUser, ensure_shop_access
from app.modules.orders import service, schemas
from app.modules.orders.models import Order, ShopOrder

router = APIRouter(tags=["Orders"])


@router.post("/checkout", response_model=schemas.OrderRead, status_code=201)
def checkout(payload: schemas.CheckoutRequest, db: DB, user: CurrentUser):
    return service.checkout(db, user, payload.address_id, payload.payment_method)


@router.get("/orders", response_model=list[schemas.OrderRead])
def my_orders(db: DB, user: CurrentUser):
    return db.scalars(select(Order).where(Order.user_id == user.id).order_by(Order.created_at.desc())).all()


@router.get("/orders/{order_id}", response_model=schemas.OrderDetail)
def order_detail(order_id: UUID, db: DB, user: CurrentUser):
    return service.get_order_detail(db, user, order_id)


@router.post("/orders/shop-orders/{part_id}/cancel", response_model=schemas.ShopOrderRead)
def cancel(part_id: UUID, db: DB, user: CurrentUser):
    return service.customer_cancel(db, user, part_id)


@router.post("/orders/shop-orders/{part_id}/received", response_model=schemas.ShopOrderRead)
def received(part_id: UUID, db: DB, user: CurrentUser):
    return service.customer_received(db, user, part_id)


@router.get("/seller/shops/{shop_id}/orders", response_model=list[schemas.ShopOrderRead])
def seller_shop_orders(shop_id: UUID, db: DB, user: CurrentUser):
    ensure_shop_access(db, user, shop_id)
    return db.scalars(select(ShopOrder).where(ShopOrder.shop_id == shop_id).order_by(ShopOrder.created_at.desc())).all()


@router.post("/seller/shop-orders/{part_id}/advance", response_model=schemas.ShopOrderRead)
def advance_order(part_id: UUID, db: DB, user: CurrentUser):
    return service.seller_advance(db, user, part_id)
