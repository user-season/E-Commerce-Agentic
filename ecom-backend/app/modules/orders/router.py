from uuid import UUID
from fastapi import APIRouter, Query
from sqlalchemy import select
from app.api.deps import DB, CurrentUser, ensure_shop_access
from app.modules.orders import service, schemas
from app.modules.orders.models import Order, ShopOrder

router = APIRouter(tags=["Orders"])


@router.post("/checkout", response_model=schemas.OrderRead, status_code=201)
def checkout(payload: schemas.CheckoutRequest, db: DB, user: CurrentUser):
    return service.checkout(
        db, user, payload.address_id, payload.payment_method, payload.cart_item_ids,
        expected_total=payload.expected_total, quote_token=payload.quote_token,
        idempotency_key=payload.idempotency_key,
    )


@router.post("/checkout/quote", response_model=schemas.CheckoutQuoteRead)
def checkout_quote(payload: schemas.CheckoutQuoteRequest, db: DB, user: CurrentUser):
    return service.checkout_quote(db, user, payload.address_id, payload.payment_method, payload.cart_item_ids)


@router.post("/checkout/direct/quote", response_model=schemas.DirectCheckoutQuoteRead)
def direct_checkout_quote(payload: schemas.DirectCheckoutQuoteRequest, db: DB, user: CurrentUser):
    return service.direct_checkout_quote(
        db, user, payload.address_id, payload.payment_method, payload.variant_id, payload.quantity,
    )


@router.post("/checkout/direct", response_model=schemas.OrderRead, status_code=201)
def direct_checkout(payload: schemas.DirectCheckoutRequest, db: DB, user: CurrentUser):
    return service.direct_checkout(
        db, user, payload.address_id, payload.payment_method, payload.variant_id, payload.quantity,
        expected_total=payload.expected_total, quote_token=payload.quote_token,
        idempotency_key=payload.idempotency_key,
    )


@router.get("/orders", response_model=schemas.OrderPage)
def my_orders(
    db: DB,
    user: CurrentUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    return service.list_customer_orders(db, user, page=page, page_size=page_size)


@router.get("/orders/{order_id}", response_model=schemas.OrderDetail)
def order_detail(order_id: UUID, db: DB, user: CurrentUser):
    return service.get_order_detail(db, user, order_id)


@router.post("/orders/shop-orders/{part_id}/cancel", response_model=schemas.ShopOrderRead)
def cancel(part_id: UUID, db: DB, user: CurrentUser):
    return service.customer_cancel(db, user, part_id)


@router.post("/orders/shop-orders/{part_id}/received", response_model=schemas.ShopOrderRead)
def received(part_id: UUID, db: DB, user: CurrentUser):
    return service.customer_received(db, user, part_id)


@router.get("/seller/shops/{shop_id}/orders", response_model=schemas.SellerOrderPage)
def seller_shop_orders(
    shop_id: UUID,
    db: DB,
    user: CurrentUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status: str | None = Query(
        default=None,
        pattern="^(PENDING|CONFIRMED|PROCESSING|SHIPPED|DELIVERED|CANCELLED)$",
    ),
):
    ensure_shop_access(db, user, shop_id)
    return service.list_seller_shop_orders(db, shop_id, page=page, page_size=page_size, status=status)


@router.post("/seller/shop-orders/{part_id}/advance", response_model=schemas.ShopOrderRead)
def advance_order(part_id: UUID, db: DB, user: CurrentUser):
    return service.seller_advance(db, user, part_id)


@router.post("/seller/shop-orders/{part_id}/cancel", response_model=schemas.ShopOrderRead)
def seller_cancel_order(part_id: UUID, db: DB, user: CurrentUser):
    return service.seller_cancel(db, user, part_id)
