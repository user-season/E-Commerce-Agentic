from collections import defaultdict
import hashlib
import hmac
import json
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import ensure_shop_access
from app.core.errors import conflict, forbidden, not_found
from app.core.config import get_settings
from app.modules.carts.models import Cart, CartItem
from app.modules.catalog.models import Product, ProductVariant, Category
from app.modules.inventory.models import Inventory, InventoryMovement
from app.modules.notifications.service import notify_user
from app.modules.orders.models import Order, OrderItem, ShopOrder, OrderStatusHistory
from app.modules.orders.repository import (
    order_lines, order_lines_for_shop_orders, shop_orders, shop_orders_for_orders,
)
from app.modules.orders.schemas import (
    OrderPage, OrderRead, OrderSummary, OrderItemSummary, OrderDetail,
    SellerOrderPage, SellerShopOrderRead, ShopOrderRead, ShopOrderDetail, OrderItemRead,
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


def _checkout_data(db: Session, user: User, address_id: UUID, payment_method: str,
                   cart_item_ids: list[UUID]):
    """Shared quote/commit validation. No inventory or cart mutations here."""
    if payment_method != "COD":
        raise conflict("Only COD is implemented. Online payment gateway is not connected")
    address = db.scalar(select(Address).where(Address.id == address_id, Address.user_id == user.id)
                        .with_for_update().execution_options(populate_existing=True))
    if not address:
        raise not_found("Address")
    cart = db.scalar(select(Cart).where(Cart.user_id == user.id).with_for_update())
    if not cart:
        raise conflict("Cart is empty")
    if not cart_item_ids or len(cart_item_ids) != len(set(cart_item_ids)):
        raise conflict("Select distinct cart items")
    items = db.scalars(select(CartItem).where(CartItem.cart_id == cart.id, CartItem.id.in_(cart_item_ids))
                       .order_by(CartItem.variant_id).with_for_update()
                       .execution_options(populate_existing=True)).all()
    if len(items) != len(cart_item_ids):
        raise conflict("One or more selected cart items are unavailable")
    # Acquire locks by entity type, then primary key, for every checkout. Locking
    # each line's variant -> product -> shop/category -> inventory would let
    # overlapping carts acquire shared rows in opposite orders.
    variant_ids = sorted({item.variant_id for item in items})
    variants = db.scalars(
        select(ProductVariant).where(ProductVariant.id.in_(variant_ids))
        .order_by(ProductVariant.id).with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    variants_by_id = {variant.id: variant for variant in variants}
    if len(variants_by_id) != len(variant_ids):
        raise conflict("Variant is no longer available")

    product_ids = sorted({variant.product_id for variant in variants})
    products = db.scalars(
        select(Product).where(Product.id.in_(product_ids))
        .order_by(Product.id).with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    products_by_id = {product.id: product for product in products}

    shop_ids = sorted({product.shop_id for product in products})
    shops = db.scalars(
        select(Shop).where(Shop.id.in_(shop_ids))
        .order_by(Shop.id).with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    shops_by_id = {shop.id: shop for shop in shops}

    category_ids = sorted({product.category_id for product in products})
    categories = db.scalars(
        select(Category).where(Category.id.in_(category_ids))
        .order_by(Category.id).with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    categories_by_id = {category.id: category for category in categories}

    stocks = db.scalars(
        select(Inventory).where(Inventory.variant_id.in_(variant_ids))
        .order_by(Inventory.variant_id).with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    stocks_by_variant_id = {stock.variant_id: stock for stock in stocks}

    grouped = defaultdict(list)
    reservations = []
    quote_lines = []
    total = Decimal("0.00")
    for cart_item in items:
        variant = variants_by_id[cart_item.variant_id]
        if not variant.is_active:
            raise conflict("Variant is no longer available")
        product = products_by_id.get(variant.product_id)
        if not product:
            raise conflict("A product is no longer available")
        shop = shops_by_id.get(product.shop_id)
        category = categories_by_id.get(product.category_id)
        if (product.status != "approved" or not shop or shop.status != "active" or shop.is_on_vacation
                or not category or not category.is_active):
            raise conflict("A product is no longer available")
        stock = stocks_by_variant_id.get(variant.id)
        if stock is None or stock.quantity_on_hand - stock.quantity_reserved < cart_item.quantity:
            raise conflict(f"Insufficient inventory for SKU {variant.sku}")
        reservations.append((stock, cart_item.quantity))
        subtotal = variant.price * cart_item.quantity
        total += subtotal
        grouped[shop.id].append((product, variant, cart_item.quantity, subtotal))
        quote_lines.append([str(cart_item.id), str(variant.id), str(shop.id), cart_item.quantity,
                            format(variant.price, ".2f")])
    snapshot = {key: getattr(address, key) for key in (
        "recipient_name", "recipient_phone", "province", "district", "ward", "address_line")}
    # Explicit MVP policy: every shop ships free. Recompute this at commit too.
    quote = {"subtotal_amount": total, "shipping_amount": Decimal("0.00"),
             "total_amount": total, "shipping_policy": "FREE_SHIPPING", "shops": [
                 {"shop_id": shop_id, "subtotal_amount": sum((line[3] for line in lines), Decimal("0.00")),
                  "shipping_amount": Decimal("0.00"),
                  "total_amount": sum((line[3] for line in lines), Decimal("0.00"))}
                 for shop_id, lines in sorted(grouped.items())]}
    quote["lines"] = [{"cart_item_id": row[0], "quantity": row[3], "unit_price": Decimal(row[4]),
                       "total_amount": Decimal(row[4]) * row[3]} for row in quote_lines]
    consent = json.dumps({"user": str(user.id), "address_id": str(address_id), "address": snapshot,
                          "lines": quote_lines, "shipping_policy": quote["shipping_policy"],
                          "shipping_amount": "0.00", "payment_method": payment_method},
                         sort_keys=True, separators=(",", ":"))
    quote["quote_token"] = hmac.new(get_settings().JWT_SECRET.encode(),
                                   ("checkout-quote:" + consent).encode(), hashlib.sha256).hexdigest()
    return items, grouped, reservations, snapshot, quote


def checkout_quote(db: Session, user: User, address_id: UUID, payment_method: str,
                   cart_item_ids: list[UUID]):
    return _checkout_data(db, user, address_id, payment_method, cart_item_ids)[4]


def _direct_checkout_data(db: Session, user: User, address_id: UUID, payment_method: str,
                          variant_id: UUID, quantity: int):
    """Shared direct-checkout quote/commit validation. Never mutates cart or inventory."""
    if payment_method != "COD":
        raise conflict("Only COD is implemented. Online payment gateway is not connected")
    if quantity < 1 or quantity > 99:
        raise conflict("Quantity must be between 1 and 99")
    address = db.scalar(select(Address).where(Address.id == address_id, Address.user_id == user.id)
                        .with_for_update().execution_options(populate_existing=True))
    if not address:
        raise not_found("Address")
    # Preserve the exact entity-type lock ordering used by cart checkout:
    # ProductVariant -> Product -> Shop -> Category -> Inventory.
    variant = db.scalar(
        select(ProductVariant).where(ProductVariant.id == variant_id)
        .order_by(ProductVariant.id).with_for_update()
        .execution_options(populate_existing=True)
    )
    if not variant or not variant.is_active:
        raise conflict("Variant is no longer available")
    product = db.scalar(
        select(Product).where(Product.id == variant.product_id)
        .order_by(Product.id).with_for_update()
        .execution_options(populate_existing=True)
    )
    if not product:
        raise conflict("A product is no longer available")
    shop = db.scalar(
        select(Shop).where(Shop.id == product.shop_id)
        .order_by(Shop.id).with_for_update()
        .execution_options(populate_existing=True)
    )
    category = db.scalar(
        select(Category).where(Category.id == product.category_id)
        .order_by(Category.id).with_for_update()
        .execution_options(populate_existing=True)
    )
    if (product.status != "approved" or not shop or shop.status != "active" or shop.is_on_vacation
            or not category or not category.is_active):
        raise conflict("A product is no longer available")
    stock = db.scalar(
        select(Inventory).where(Inventory.variant_id == variant.id)
        .order_by(Inventory.variant_id).with_for_update()
        .execution_options(populate_existing=True)
    )
    if stock is None or stock.quantity_on_hand - stock.quantity_reserved < quantity:
        raise conflict(f"Insufficient inventory for SKU {variant.sku}")

    subtotal = variant.price * quantity
    snapshot = {key: getattr(address, key) for key in (
        "recipient_name", "recipient_phone", "province", "district", "ward", "address_line")}
    quote_line = [str(variant.id), str(shop.id), quantity, format(variant.price, ".2f")]
    quote = {
        "subtotal_amount": subtotal,
        "shipping_amount": Decimal("0.00"),
        "total_amount": subtotal,
        "shipping_policy": "FREE_SHIPPING",
        "shops": [{
            "shop_id": shop.id,
            "subtotal_amount": subtotal,
            "shipping_amount": Decimal("0.00"),
            "total_amount": subtotal,
        }],
        "line": {
            "variant_id": variant.id,
            "quantity": quantity,
            "unit_price": variant.price,
            "total_amount": subtotal,
        },
    }
    consent = json.dumps({
        "user": str(user.id),
        "address_id": str(address_id),
        "address": snapshot,
        "line": quote_line,
        "shipping_policy": quote["shipping_policy"],
        "shipping_amount": "0.00",
        "payment_method": payment_method,
    }, sort_keys=True, separators=(",", ":"))
    quote["quote_token"] = hmac.new(
        get_settings().JWT_SECRET.encode(),
        ("direct-checkout-quote:" + consent).encode(),
        hashlib.sha256,
    ).hexdigest()
    return product, variant, shop, stock, snapshot, quote


def direct_checkout_quote(db: Session, user: User, address_id: UUID, payment_method: str,
                          variant_id: UUID, quantity: int):
    return _direct_checkout_data(db, user, address_id, payment_method, variant_id, quantity)[5]


def direct_checkout(db: Session, user: User, address_id: UUID, payment_method: str,
                    variant_id: UUID, quantity: int, expected_total: Decimal,
                    quote_token: str, idempotency_key: UUID) -> Order:
    request_hash = hashlib.sha256(json.dumps({
        "mode": "direct",
        "address": str(address_id),
        "payment": payment_method,
        "variant_id": str(variant_id),
        "quantity": quantity,
        "expected_total": format(expected_total, ".2f"),
        "quote": quote_token,
    }, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    db.get(User, user.id, with_for_update=True, populate_existing=True)
    existing = db.scalar(select(Order).where(Order.user_id == user.id, Order.idempotency_key == idempotency_key))
    if existing:
        if existing.checkout_request_hash != request_hash:
            raise conflict("Idempotency key was already used for a different checkout")
        return existing
    product, variant, shop, stock, snapshot, quote = _direct_checkout_data(
        db, user, address_id, payment_method, variant_id, quantity,
    )
    if expected_total != quote["total_amount"] or not hmac.compare_digest(quote_token, quote["quote_token"]):
        raise conflict("Product prices changed or quote expired. Refresh the quote and confirm the new total")
    stock.quantity_reserved += quantity
    total = quote["total_amount"]
    order = Order(
        user_id=user.id,
        order_number=f"NAOH-{uuid4().hex[:16].upper()}",
        status="PENDING",
        total_amount=total,
        shipping_address_snapshot=snapshot,
        shipping_amount=quote["shipping_amount"],
        shipping_policy=quote["shipping_policy"],
        idempotency_key=idempotency_key,
        checkout_request_hash=request_hash,
    )
    db.add(order)
    db.flush()
    shop_order = ShopOrder(
        order_id=order.id,
        shop_id=shop.id,
        status="PENDING",
        subtotal_amount=total,
    )
    db.add(shop_order)
    db.flush()
    db.add(OrderItem(
        shop_order_id=shop_order.id,
        product_id=product.id,
        variant_id=variant.id,
        product_name=product.name,
        sku_snapshot=variant.sku,
        attributes_snapshot=dict(variant.attributes),
        unit_price=variant.price,
        quantity=quantity,
        total_amount=total,
    ))
    db.add(Payment(order_id=order.id, method="COD", amount=total, status="PENDING"))
    notify_user(
        db,
        user_id=user.id,
        category="order",
        title="Đặt hàng thành công",
        body=f"Đơn hàng #{order.order_number} đã được ghi nhận và đang chờ gian hàng xác nhận.",
        link_url=f"/account/orders/{order.id}",
    )
    db.commit()
    db.refresh(order)
    return order


def checkout(db: Session, user: User, address_id: UUID, payment_method: str,
             cart_item_ids: list[UUID], expected_total: Decimal,
             quote_token: str, idempotency_key: UUID) -> Order:
    request_hash = hashlib.sha256(json.dumps({
        "address": str(address_id), "payment": payment_method,
        "items": sorted(str(item) for item in cart_item_ids),
        "expected_total": format(expected_total, ".2f"), "quote": quote_token,
    }, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    # A durable user row serializes same-user requests before checking the key.
    # Cart may already be empty on a retry. The unique DB constraint is a second guard.
    db.get(User, user.id, with_for_update=True, populate_existing=True)
    existing = db.scalar(select(Order).where(Order.user_id == user.id, Order.idempotency_key == idempotency_key))
    if existing:
        if existing.checkout_request_hash != request_hash:
            raise conflict("Idempotency key was already used for a different checkout")
        return existing
    items, grouped, reservations, snapshot, quote = _checkout_data(
        db, user, address_id, payment_method, cart_item_ids)
    if expected_total != quote["total_amount"] or not hmac.compare_digest(quote_token, quote["quote_token"]):
        raise conflict("Product prices changed or quote expired. Refresh the quote and confirm the new total")
    for stock, quantity in reservations:
        stock.quantity_reserved += quantity
    total = quote["total_amount"]
    order = Order(user_id=user.id, order_number=f"NAOH-{uuid4().hex[:16].upper()}",
                  status="PENDING", total_amount=total, shipping_address_snapshot=snapshot,
                  shipping_amount=quote["shipping_amount"], shipping_policy=quote["shipping_policy"],
                  idempotency_key=idempotency_key, checkout_request_hash=request_hash)
    db.add(order)
    db.flush()
    for shop_id, lines in grouped.items():
        shop_order = ShopOrder(order_id=order.id, shop_id=shop_id, status="PENDING",
                               subtotal_amount=sum((line[3] for line in lines), Decimal("0.00")))
        db.add(shop_order)
        db.flush()
        for product, variant, qty, line_total in lines:
            db.add(OrderItem(shop_order_id=shop_order.id, product_id=product.id, variant_id=variant.id,
                             product_name=product.name, sku_snapshot=variant.sku,
                             attributes_snapshot=dict(variant.attributes), unit_price=variant.price,
                             quantity=qty, total_amount=line_total))
    db.add(Payment(order_id=order.id, method="COD", amount=total, status="PENDING"))
    notify_user(
        db,
        user_id=user.id,
        category="order",
        title="Đặt hàng thành công",
        body=f"Đơn hàng #{order.order_number} đã được ghi nhận và đang chờ gian hàng xác nhận.",
        link_url=f"/account/orders/{order.id}",
    )
    for item in items:
        db.delete(item)
    db.commit()
    db.refresh(order)
    return order


def list_customer_orders(db: Session, user: User, *, page: int = 1, page_size: int = 20) -> OrderPage:
    base_query = select(Order).where(Order.user_id == user.id)
    total = db.scalar(select(func.count()).select_from(base_query.subquery())) or 0
    orders = db.scalars(
        base_query.order_by(Order.created_at.desc(), Order.id)
        .offset((page - 1) * page_size).limit(page_size)
    ).all()
    order_ids = [order.id for order in orders]
    parts = shop_orders_for_orders(db, order_ids)
    part_ids = [part.id for part in parts]
    lines_by_part: dict[UUID, list[OrderItem]] = defaultdict(list)
    for line in order_lines_for_shop_orders(db, part_ids):
        lines_by_part[line.shop_order_id].append(line)
    shops = {shop.id: shop for shop in db.scalars(
        select(Shop).where(Shop.id.in_({part.shop_id for part in parts}))
    ).all()} if parts else {}
    parts_by_order: dict[UUID, list[ShopOrder]] = defaultdict(list)
    for part in parts:
        parts_by_order[part.order_id].append(part)

    summaries = []
    for order in orders:
        items = [
            OrderItemSummary(
                product_id=line.product_id,
                product_name=line.product_name,
                sku_snapshot=line.sku_snapshot,
                quantity=line.quantity,
                shop_id=part.shop_id,
                shop_name=shops[part.shop_id].name if part.shop_id in shops else "Cửa hàng không còn tồn tại",
            )
            for part in parts_by_order[order.id]
            for line in lines_by_part[part.id]
        ]
        summaries.append(OrderSummary.model_validate({
            "id": order.id,
            "order_number": order.order_number,
            "status": order.status,
            "total_amount": order.total_amount,
            "shipping_amount": order.shipping_amount,
            "shipping_policy": order.shipping_policy,
            "items": items,
        }))
    return OrderPage(items=summaries, page=page, page_size=page_size, total=total,
                     total_pages=(total + page_size - 1) // page_size)


def list_seller_shop_orders(
    db: Session,
    shop_id: UUID,
    *,
    page: int = 1,
    page_size: int = 20,
    status: str | None = None,
) -> SellerOrderPage:
    base_query = select(ShopOrder).where(ShopOrder.shop_id == shop_id)
    if status is not None:
        base_query = base_query.where(ShopOrder.status == status)
    total = db.scalar(select(func.count()).select_from(base_query.subquery())) or 0
    parts = db.scalars(
        base_query.order_by(ShopOrder.created_at.desc(), ShopOrder.id)
        .offset((page - 1) * page_size).limit(page_size)
    ).all()
    order_ids = {part.order_id for part in parts}
    orders = {order.id: order for order in db.scalars(
        select(Order).where(Order.id.in_(order_ids))
    ).all()} if order_ids else {}
    user_ids = {order.user_id for order in orders.values()}
    customers = {customer.id: customer for customer in db.scalars(
        select(User).where(User.id.in_(user_ids))
    ).all()} if user_ids else {}
    lines_by_part: dict[UUID, list[OrderItem]] = defaultdict(list)
    for line in order_lines_for_shop_orders(db, [part.id for part in parts]):
        lines_by_part[line.shop_order_id].append(line)
    results = [SellerShopOrderRead.model_validate({
        "id": part.id,
        "order_id": part.order_id,
        "shop_id": part.shop_id,
        "status": part.status,
        "subtotal_amount": part.subtotal_amount,
        "order_number": orders[part.order_id].order_number if part.order_id in orders else str(part.order_id),
        "customer_name": customers[orders[part.order_id].user_id].full_name
            if part.order_id in orders and orders[part.order_id].user_id in customers else "Khách hàng",
        "customer_email": customers[orders[part.order_id].user_id].email
            if part.order_id in orders and orders[part.order_id].user_id in customers else "",
        "shipping_address": orders[part.order_id].shipping_address_snapshot
            if part.order_id in orders else {},
        "items": [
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
            for line in lines_by_part[part.id]
        ],
    }) for part in parts]
    return SellerOrderPage(items=results, page=page, page_size=page_size, total=total,
                           total_pages=(total + page_size - 1) // page_size)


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


ORDER_NOTIFICATION_COPY = {
    "CONFIRMED": ("Đơn hàng đã được xác nhận", "đã được gian hàng xác nhận."),
    "PROCESSING": ("Đơn hàng đang chuẩn bị", "đang được gian hàng đóng gói và chuẩn bị giao."),
    "SHIPPED": ("Đơn hàng đang được giao", "đã bàn giao cho đơn vị vận chuyển."),
    "DELIVERED": ("Đơn hàng đã giao thành công", "đã giao thành công. Bạn có thể vào trang sản phẩm để đánh giá."),
    "CANCELLED": ("Đơn hàng đã bị hủy", "đã chuyển sang trạng thái hủy."),
}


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
    if order is not None and new_status in ORDER_NOTIFICATION_COPY:
        title, suffix = ORDER_NOTIFICATION_COPY[new_status]
        notify_user(
            db,
            user_id=order.user_id,
            category="order",
            title=title,
            body=f"Đơn hàng #{order.order_number} {suffix}",
            link_url=f"/account/orders/{order.id}",
        )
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


def seller_cancel(db: Session, user: User, part_id: UUID) -> ShopOrder:
    part = db.scalar(select(ShopOrder).where(ShopOrder.id == part_id).with_for_update())
    if not part:
        raise not_found("Shop order")
    ensure_shop_access(db, user, part.shop_id)
    if part.status not in ("PENDING", "CONFIRMED", "PROCESSING"):
        raise conflict("Seller can no longer cancel this order")
    _release_stock(db, part, consume=False)
    return _set_status(db, user, part, "CANCELLED")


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
