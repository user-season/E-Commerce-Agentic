from uuid import UUID

from sqlalchemy import event, select

from app.modules.orders.models import Order, OrderItem, ShopOrder
from app.modules.orders.service import list_customer_orders, list_seller_shop_orders
from app.modules.users.user_models import User
from tests.test_checkout_guards import purchase


def seed_order_page(db, purchase, count=8):
    buyer = db.scalar(select(User).where(User.email == "guard-buyer@example.com"))
    orders = []
    for index in range(count):
        order = Order(
            user_id=buyer.id,
            order_number=f"QUERY-ORDER-{index}",
            status="PENDING",
            total_amount=25,
            shipping_amount=0,
            shipping_policy="FREE_SHIPPING",
            shipping_address_snapshot={},
        )
        db.add(order)
        db.flush()
        part = ShopOrder(
            order_id=order.id,
            shop_id=UUID(purchase["shop_id"]),
            status="PENDING",
            subtotal_amount=25,
        )
        db.add(part)
        db.flush()
        db.add(OrderItem(
            shop_order_id=part.id,
            product_id=UUID(purchase["product_id"]),
            variant_id=UUID(purchase["variant_id"]),
            product_name="Query-count product",
            sku_snapshot=f"QUERY-SKU-{index}",
            attributes_snapshot={},
            unit_price=25,
            quantity=1,
            total_amount=25,
        ))
        orders.append(order)
    db.commit()
    db.expire_all()
    return buyer, orders


def capture_statement_count(db, action):
    statements = []
    connection = db.connection()

    def capture_sql(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(connection, "before_cursor_execute", capture_sql)
    try:
        result = action()
    finally:
        event.remove(connection, "before_cursor_execute", capture_sql)
    return result, len(statements)


def test_customer_order_page_uses_bounded_queries(db, purchase):
    buyer, _ = seed_order_page(db, purchase)

    buyer_id = buyer.id
    buyer = db.get(User, buyer_id)
    page, statement_count = capture_statement_count(
        db, lambda: list_customer_orders(db, buyer, page=1, page_size=8)
    )

    assert len(page.items) == 8
    assert all(len(order.items) == 1 for order in page.items)
    assert statement_count <= 5


def test_seller_order_page_uses_bounded_queries(db, purchase):
    _, _ = seed_order_page(db, purchase)

    page, statement_count = capture_statement_count(
        db,
        lambda: list_seller_shop_orders(
            db, UUID(purchase["shop_id"]), page=1, page_size=8
        ),
    )

    assert len(page.items) == 8
    assert all(len(order.items) == 1 for order in page.items)
    assert statement_count <= 5
