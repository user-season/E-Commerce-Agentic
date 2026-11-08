"""A total alone is not consent: bind each SKU price and selected quantity."""
from decimal import Decimal
from uuid import UUID

from app.modules.catalog.models import ProductVariant
from tests.test_checkout_guards import purchase, assert_untouched  # noqa: F401


def test_equal_total_with_changed_unit_prices_still_requires_new_quote(client, db, purchase):
    # Two different SKUs: +5 and -5 keep total unchanged but change the agreement.
    product = purchase['product_id']
    # Approved product SKU edits are intentionally restricted, so add test data directly.
    from app.modules.inventory.models import Inventory
    variant = ProductVariant(product_id=UUID(product), sku='SECOND-CONSENT-SKU', price=Decimal('25.00'), attributes={})
    db.add(variant)
    db.flush()
    db.add(Inventory(variant_id=variant.id, quantity_on_hand=1, quantity_reserved=0))
    db.commit()
    added = client.post('/api/v1/cart/items', headers=purchase['buyer'], json={'variant_id': str(variant.id), 'quantity': 1})
    assert added.status_code == 201, added.text
    cart = client.get('/api/v1/cart', headers=purchase['buyer']).json()
    payload = {**purchase['payload'], 'cart_item_ids': [line['id'] for line in cart['items']]}
    quote = client.post('/api/v1/checkout/quote', headers=purchase['buyer'], json=payload).json()
    assert quote['total_amount'] == '50.00'
    payload.update(quote_token=quote['quote_token'], expected_total=quote['total_amount'])
    first = db.get(ProductVariant, UUID(purchase['variant_id']))
    first.price = Decimal('30.00')
    variant.price = Decimal('20.00')
    db.commit()
    result = client.post('/api/v1/checkout', headers=purchase['buyer'], json=payload)
    assert result.status_code == 409, result.text
    from sqlalchemy import func, select
    from app.modules.orders.models import Order
    from app.modules.payments.models import Payment
    assert db.scalar(select(func.count()).select_from(Order)) == 0
    assert db.scalar(select(func.count()).select_from(Payment)) == 0
    stocks = db.query(Inventory).all()
    assert all(stock.quantity_reserved == 0 for stock in stocks)
    assert len(client.get('/api/v1/cart', headers=purchase['buyer']).json()['items']) == 2
