from uuid import UUID

from sqlalchemy import event, select

from app.modules.carts.models import CartItem
from app.modules.carts.service import view_cart
from app.modules.catalog.models import ProductImage, ProductVariant
from app.modules.inventory.models import Inventory
from app.modules.users.user_models import User
from tests.test_checkout_guards import purchase


def test_cart_read_uses_bounded_queries_and_preserves_line_data(db, purchase):
    original_item = db.scalar(select(CartItem).where(CartItem.variant_id == UUID(purchase['variant_id'])))
    for index in range(4):
        variant = ProductVariant(
            product_id=UUID(purchase['product_id']), sku=f'QUERY-{index}', price=25 + index,
            attributes={'size': str(index)},
        )
        db.add(variant)
        db.flush()
        if index < 3:
            db.add(Inventory(variant_id=variant.id, quantity_on_hand=index + 2, quantity_reserved=1))
        db.add(CartItem(cart_id=original_item.cart_id, variant_id=variant.id, quantity=index + 1))

    db.add_all([
        ProductImage(id=UUID('00000000-0000-0000-0000-000000000002'), product_id=UUID(purchase['product_id']),
                    url='https://example.com/later.jpg', sort_order=0),
        ProductImage(id=UUID('00000000-0000-0000-0000-000000000001'), product_id=UUID(purchase['product_id']),
                    url='https://example.com/first.jpg', sort_order=0),
    ])
    db.commit()

    user = db.scalar(select(User).where(User.email == 'guard-buyer@example.com'))
    user_id = user.id
    db.expire_all()
    user = db.get(User, user_id)
    statements = []
    connection = db.connection()

    def capture_sql(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(connection, 'before_cursor_execute', capture_sql)
    try:
        cart = view_cart(db, user)
    finally:
        event.remove(connection, 'before_cursor_execute', capture_sql)

    assert len(cart.items) == 5
    assert len(statements) <= 3
    assert all(line.product_id == UUID(purchase['product_id']) for line in cart.items)
    assert all(line.shop_id == UUID(purchase['shop_id']) for line in cart.items)
    assert all(line.image_url == 'https://example.com/first.jpg' for line in cart.items)
    assert {line.sku: line.available_quantity for line in cart.items if line.sku.startswith('QUERY-')} == {
        'QUERY-0': 1, 'QUERY-1': 2, 'QUERY-2': 3, 'QUERY-3': 0,
    }
