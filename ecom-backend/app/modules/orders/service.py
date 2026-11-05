from collections import defaultdict
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import ensure_shop_access
from app.core.errors import conflict, forbidden, not_found
from app.modules.carts.models import Cart, CartItem
from app.modules.catalog.models import Product, ProductVariant
from app.modules.inventory.models import Inventory, InventoryMovement
from app.modules.orders.models import Order, OrderItem, ShopOrder, OrderStatusHistory
from app.modules.orders.repository import shop_orders, order_lines
from app.modules.orders.schemas import (
    OrderRead, OrderSummary, OrderItemSummary, OrderDetail,
    ShopOrderRead, ShopOrderDetail, OrderItemRead,
)
from app.modules.payments.models import Payment
from app.modules.sellers.seller_models import Shop
from app.modules.shipping.models import Shipment
from app.modules.users.user_models import Address, User


SELLER_TRANSITIONS = {
    "PENDING": "CONFIRMED",
    "CONFIRMED": "PROCESSING",
    "PROCESSING": "SHIPPED",
}


def _order_summary(db: Session, order: Order):
    parts = shop_orders(db, order.id)
    states = {part.status for part in parts}
    if states == {"CANCELLED"}:
        order.status = "CANCELLED"
    elif states.issubset({"DELIVERED", "CANCELLED"}):
        order.status = "COMPLETED"
    elif states == {"PENDING"}:
        order.status = "PENDING"
    else:
        order.status = "IN_PROGRESS"


def checkout(
    db: Session,
    user: User,
    address_id: UUID,
    payment_method: str,
    cart_item_ids: list[UUID] | None = None,
) -> Order:
    # Only COD is implemented; never accept a fake online-payment success.
    if payment_method != "COD":
        raise conflict("Only COD is implemented. Online payment gateway is not connected")
    address = db.scalar(select(Address).where(Address.id == address_id, Address.user_id == user.id))
    if not address:
        raise not_found("Address")
    cart = db.scalar(select(Cart).where(Cart.user_id == user.id).with_for_update())
    if not cart:
        raise conflict("Cart is empty")
    items_query = select(CartItem).where(CartItem.cart_id == cart.id)
    if cart_item_ids is not None:
        if not cart_item_ids:
            raise conflict("Select at least one cart item")
        if len(cart_item_ids) != len(set(cart_item_ids)):
            raise conflict("Duplicate cart item IDs are not allowed")
        items_query = items_query.where(CartItem.id.in_(cart_item_ids))
    items = db.scalars(
        items_query.order_by(CartItem.variant_id).with_for_update()
    ).all()
    if not items:
        raise conflict("Cart is empty or selected cart items do not exist")
    if cart_item_ids is not None and len(items) != len(cart_item_ids):
        raise conflict("One or more selected cart items are unavailable")

    # Lock inventory rows in deterministic SKU order to prevent overselling.
    grouped = defaultdict(list)
    total = Decimal("0")
    for cart_item in items:
        variant = db.get(ProductVariant, cart_item.variant_id)
        if variant is None or not variant.is_active:
            raise conflict("Variant is no longer available")
        product = db.get(Product, variant.product_id)
        shop = db.get(Shop, product.shop_id)
        if product.status != "approved" or shop.status != "active" or shop.is_on_vacation:
            raise conflict("A product is no longer available")
        stock = db.scalar(select(Inventory).where(Inventory.variant_id == variant.id).with_for_update())
        if stock is None or stock.quantity_on_hand - stock.quantity_reserved < cart_item.quantity:
            raise conflict(f"Insufficient inventory for SKU {variant.sku}")
        stock.quantity_reserved += cart_item.quantity
        subtotal = variant.price * cart_item.quantity
        total += subtotal
        grouped[shop.id].append((product, variant, cart_item.quantity, subtotal))

    snapshot = {
        "recipient_name": address.recipient_name,
        "recipient_phone": address.recipient_phone,
        "province": address.province,
        "district": address.district,
        "ward": address.ward,
        "address_line": address.address_line,
    }
    order = Order(
        user_id=user.id, order_number=f"NAOH-{uuid4().hex[:16].upper()}",
        status="PENDING", total_amount=total,
        shipping_address_snapshot=snapshot,
    )
    db.add(order)
    db.flush()
    for shop_id, lines in grouped.items():
        shop_order = ShopOrder(
            order_id=order.id, shop_id=shop_id, status="PENDING",
            subtotal_amount=sum((line[3] for line in lines), Decimal("0")),
        )
        db.add(shop_order)
        db.flush()
        for product, variant, qty, line_total in lines:
            db.add(OrderItem(
                shop_order_id=shop_order.id, product_id=product.id, variant_id=variant.id,
                product_name=product.name, sku_snapshot=variant.sku,
                attributes_snapshot=dict(variant.attributes), unit_price=variant.price,
                quantity=qty, total_amount=line_total,
            ))
    db.add(Payment(order_id=order.id, method="COD", amount=total, status="PENDING"))
    for item in items:
        db.delete(item)
    db.commit()
    db.refresh(order)
    return order


def list_customer_orders(db: Session, user: User):
    orders = db.scalars(
        select(Order).where(Order.user_id == user.id).order_by(Order.created_at.desc())
    ).all()
    summaries = []
    for order in orders:
        items = []
        for part in shop_orders(db, order.id):
            shop = db.get(Shop, part.shop_id)
            items.extend(
                OrderItemSummary(
                    product_id=line.product_id,
                    product_name=line.product_name,
                    sku_snapshot=line.sku_snapshot,
                    quantity=line.quantity,
                    shop_id=part.shop_id,
                    shop_name=shop.name if shop else "Cửa hàng không còn tồn tại",
                )
                for line in order_lines(db, part.id)
            )
        summaries.append(OrderSummary.model_validate({
            "id": order.id,
            "order_number": order.order_number,
            "status": order.status,
            "total_amount": order.total_amount,
            "items": items,
        }))
    return summaries


def get_order_detail(db: Session, user: User, order_id: UUID) -> OrderDetail:
    order = db.get(Order, order_id)
    if not order or order.user_id != user.id:
        raise not_found("Order")
    pieces = []
    for part in shop_orders(db, order.id):
        shop = db.get(Shop, part.shop_id)
        pieces.append(ShopOrderDetail(
            order=ShopOrderRead.model_validate(part),
            shop_name=shop.name if shop else "Cửa hàng không còn tồn tại",
            items=[
                OrderItemRead(
                    id=line.id,
                    product_id=line.product_id,
                    product_name=line.product_name,
                    sku_snapshot=line.sku_snapshot,
                    attributes_snapshot=line.attributes_snapshot,
                    unit_price=line.unit_price,
                    quantity=line.quantity,
                    total_amount=line.total_amount,
                )
                for line in order_lines(db, part.id)
            ],
        ))
    return OrderDetail(order=OrderRead.model_validate(order), shop_orders=pieces,
                       shipping_address=order.shipping_address_snapshot)


def _release_stock(db: Session, part: ShopOrder, *, consume: bool) -> None:
    for item in order_lines(db, part.id):
        stock = db.scalar(select(Inventory).where(Inventory.variant_id == item.variant_id).with_for_update())
        if not stock or stock.quantity_reserved < item.quantity:
            raise conflict("Inventory reservation inconsistent")
        stock.quantity_reserved -= item.quantity
        if consume:
            stock.quantity_on_hand -= item.quantity
            db.add(InventoryMovement(
                variant_id=item.variant_id, quantity_delta=-item.quantity,
                movement_type="SALE", reference_id=part.id,
            ))


def _set_status(db: Session, actor: User, part: ShopOrder, new_status: str):
    old = part.status
    part.status = new_status
    db.add(OrderStatusHistory(
        shop_order_id=part.id, changed_by=actor.id,
        old_status=old, new_status=new_status,
    ))
    order = db.get(Order, part.order_id)
    db.flush()
    _order_summary(db, order)
    db.commit()
    db.refresh(part)
    return part


def seller_advance(db: Session, user: User, part_id: UUID) -> ShopOrder:
    part = db.scalar(select(ShopOrder).where(ShopOrder.id == part_id).with_for_update())
    if not part:
        raise not_found("Shop order")
    shop = ensure_shop_access(db, user, part.shop_id)
    if shop.status != "active":
        raise conflict("Shop is not active")
    next_status = SELLER_TRANSITIONS.get(part.status)
    if next_status is None:
        raise conflict("No seller transition is available")
    if next_status == "SHIPPED":
        _release_stock(db, part, consume=True)
        db.add(Shipment(shop_order_id=part.id, status="SHIPPED"))
    return _set_status(db, user, part, next_status)


def customer_cancel(db: Session, user: User, part_id: UUID) -> ShopOrder:
    part = db.scalar(select(ShopOrder).where(ShopOrder.id == part_id).with_for_update())
    if not part:
        raise not_found("Shop order")
    order = db.get(Order, part.order_id)
    if order.user_id != user.id:
        raise not_found("Shop order")
    if part.status not in ("PENDING", "CONFIRMED"):
        raise conflict("Order can no longer be cancelled by customer")
    _release_stock(db, part, consume=False)
    return _set_status(db, user, part, "CANCELLED")


def customer_received(db: Session, user: User, part_id: UUID) -> ShopOrder:
    part = db.scalar(select(ShopOrder).where(ShopOrder.id == part_id).with_for_update())
    if not part:
        raise not_found("Shop order")
    order = db.get(Order, part.order_id)
    if order.user_id != user.id:
        raise not_found("Shop order")
    if part.status != "SHIPPED":
        raise conflict("Order is not shipped")
    shipment = db.scalar(select(Shipment).where(Shipment.shop_order_id == part.id))
    if shipment:
        shipment.status = "DELIVERED"
    return _set_status(db, user, part, "DELIVERED")
