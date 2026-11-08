"""Quote consent and durable retry guarantees (SQLite API, not PostgreSQL races)."""
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select

from app.modules.catalog.models import ProductVariant
from app.modules.inventory.models import Inventory
from app.modules.orders.models import Order, ShopOrder
from app.modules.payments.models import Payment
from tests.test_checkout_guards import purchase, assert_untouched  # noqa: F401


def test_checkout_locks_rows_by_entity_and_primary_key_order(client, db, purchase, monkeypatch):
    from app.modules.catalog.models import Category, Product
    from app.modules.sellers.seller_models import Shop

    original_scalars = db.scalars
    lock_queries = []
    lock_entity_types = (ProductVariant, Product, Shop, Category, Inventory)

    def capture_scalars(statement, *args, **kwargs):
        entities = [description.get("entity") for description in statement.column_descriptions]
        entity = entities[0] if entities else None
        if entity in lock_entity_types:
            lock_queries.append((entity, tuple(statement._order_by_clauses)))
        return original_scalars(statement, *args, **kwargs)

    monkeypatch.setattr(db, "scalars", capture_scalars)
    response = client.post('/api/v1/checkout/quote', headers=purchase['buyer'], json=purchase['payload'])

    assert response.status_code == 200, response.text
    assert [entity for entity, _ in lock_queries] == [
        ProductVariant, Product, Shop, Category, Inventory,
    ]
    assert [str(order_by[0]).split(".")[-1] for _, order_by in lock_queries] == [
        "id", "id", "id", "id", "variant_id",
    ]


def test_quote_is_read_only_and_exposes_final_free_shipping(client, db, purchase):
    response = client.post('/api/v1/checkout/quote', headers=purchase['buyer'], json=purchase['payload'])
    assert response.status_code == 200, response.text
    quote = response.json()
    assert quote['subtotal_amount'] == quote['total_amount'] == '25.00'
    assert quote['shipping_amount'] == '0.00'
    assert quote['shipping_policy'] == 'FREE_SHIPPING'
    assert quote['shops'] == [{'shop_id': purchase['shop_id'], 'subtotal_amount': '25.00',
                               'shipping_amount': '0.00', 'total_amount': '25.00'}]
    assert_untouched(client, db, purchase)


def test_retry_replays_committed_order_without_cart_or_second_payment(client, db, purchase):
    payload = purchase['payload']
    first = client.post('/api/v1/checkout', headers=purchase['buyer'], json=payload)
    assert first.status_code == 201, first.text
    second = client.post('/api/v1/checkout', headers=purchase['buyer'], json=payload)
    assert second.status_code == 201, second.text
    assert second.json() == first.json()
    assert second.json()['shipping_policy'] == 'FREE_SHIPPING'
    assert second.json()['shipping_amount'] == '0.00'
    for entity in (Order, ShopOrder, Payment):
        assert db.scalar(select(func.count()).select_from(entity)) == 1
    stock = db.scalar(select(Inventory).where(Inventory.variant_id == UUID(purchase['variant_id'])))
    db.refresh(stock)
    assert stock.quantity_reserved == 1
    assert client.get('/api/v1/cart', headers=purchase['buyer']).json()['items'] == []


def test_same_key_cannot_be_reused_for_changed_request(client, db, purchase):
    payload = purchase['payload']
    assert client.post('/api/v1/checkout', headers=purchase['buyer'], json=payload).status_code == 201
    response = client.post('/api/v1/checkout', headers=purchase['buyer'], json={**payload, 'expected_total': '26.00'})
    assert response.status_code == 409
    assert 'Idempotency' in response.json()['detail']
    assert db.scalar(select(func.count()).select_from(Order)) == 1


def test_replay_is_scoped_to_authenticated_user(client, db, purchase):
    assert client.post('/api/v1/checkout', headers=purchase['buyer'], json=purchase['payload']).status_code == 201
    response = client.post('/api/v1/checkout', headers=purchase['outsider'], json=purchase['payload'])
    assert response.status_code == 404


@pytest.mark.parametrize('field', ['expected_total', 'quote_token', 'idempotency_key'])
def test_missing_consent_or_retry_key_is_rejected(client, db, purchase, field):
    payload = {key: value for key, value in purchase['payload'].items() if key != field}
    response = client.post('/api/v1/checkout', headers=purchase['buyer'], json=payload)
    assert response.status_code == 422
    assert_untouched(client, db, purchase)


def test_forged_quote_cannot_approve_current_total(client, db, purchase):
    response = client.post('/api/v1/checkout', headers=purchase['buyer'], json={
        **purchase['payload'], 'quote_token': '0' * 64})
    assert response.status_code == 409
    assert_untouched(client, db, purchase)


def test_price_conflict_then_new_quote_can_use_same_uncommitted_key(client, db, purchase):
    variant = db.get(ProductVariant, UUID(purchase['variant_id']))
    variant.price = Decimal('30.00')
    db.commit()
    payload = purchase['payload']
    assert client.post('/api/v1/checkout', headers=purchase['buyer'], json=payload).status_code == 409
    assert_untouched(client, db, purchase)
    quote = client.post('/api/v1/checkout/quote', headers=purchase['buyer'], json=payload).json()
    accepted = {**payload, 'quote_token': quote['quote_token'], 'expected_total': quote['total_amount']}
    response = client.post('/api/v1/checkout', headers=purchase['buyer'], json=accepted)
    assert response.status_code == 201, response.text
    assert response.json()['total_amount'] == '30.00'


def test_quote_binds_address_snapshot_and_quantity(client, db, purchase):
    from app.modules.users.user_models import Address
    address = db.get(Address, UUID(purchase['payload']['address_id']))
    address.address_line = 'Changed after quotation'
    db.commit()
    response = client.post('/api/v1/checkout', headers=purchase['buyer'], json=purchase['payload'])
    assert response.status_code == 409
    assert_untouched(client, db, purchase)


def test_multi_shop_quote_and_order_only_consume_selected_lines(client, db, purchase):
    from tests.test_marketplace_flow import create_approved_category_product
    from app.modules.sellers.seller_models import Shop
    buyer_id = db.get(Shop, UUID(purchase['shop_id'])).owner_id
    second_shop = Shop(owner_id=buyer_id, name='Second Shop', slug='second-checkout-shop', status='active')
    db.add(second_shop)
    db.commit()
    _, product = create_approved_category_product(client, purchase['admin'], purchase['seller'],
                                                  str(second_shop.id), 'second-checkout')
    variant = client.get(f'/api/v1/products/{product}').json()['variants'][0]['id']
    assert client.post('/api/v1/cart/items', headers=purchase['buyer'], json={'variant_id': variant, 'quantity': 1}).status_code == 201
    cart = client.get('/api/v1/cart', headers=purchase['buyer']).json()
    payload = {**purchase['payload'], 'cart_item_ids': [line['id'] for line in cart['items']]}
    quote = client.post('/api/v1/checkout/quote', headers=purchase['buyer'], json=payload).json()
    assert quote['total_amount'] == '50.00'
    assert len(quote['shops']) == 2
    assert all(row['shipping_amount'] == '0.00' for row in quote['shops'])
    payload.update(quote_token=quote['quote_token'], expected_total=quote['total_amount'])
    result = client.post('/api/v1/checkout', headers=purchase['buyer'], json=payload)
    assert result.status_code == 201, result.text
    assert result.json()['total_amount'] == '50.00'
    assert db.scalar(select(func.count()).select_from(ShopOrder)) == 2
    payment = db.scalar(select(Payment))
    assert payment.amount == Decimal('50.00') and payment.status == 'PENDING'
