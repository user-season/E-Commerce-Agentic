"""Atomic checkout guards, price consent, vacation and owned review tests on SQLite."""
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select

from app.modules.catalog.models import Category, ProductVariant
from app.modules.inventory.models import Inventory
from app.modules.orders.models import Order
from app.modules.payments.models import Payment
from app.modules.reviews.models import ProductReview
from tests.test_marketplace_flow import create_approved_category_product, create_seller_shop, register_and_login


@pytest.fixture
def purchase(client, db):
    admin, seller, shop_id = create_seller_shop(client, db, 'checkout-guards')
    category_id, product_id = create_approved_category_product(client, admin, seller, shop_id, 'checkout-guards')
    variant_id = client.get(f'/api/v1/products/{product_id}').json()['variants'][0]['id']
    _, buyer = register_and_login(client, 'guard-buyer@example.com')
    _, outsider = register_and_login(client, 'guard-outsider@example.com')
    address = client.post('/api/v1/users/me/addresses', headers=buyer, json={
        'recipient_name': 'Buyer', 'recipient_phone': '0900000000', 'province': 'HCM',
        'district': '1', 'ward': 'A', 'address_line': 'Test fixture',
    })
    assert address.status_code == 201, address.text
    added = client.post('/api/v1/cart/items', headers=buyer, json={'variant_id': variant_id, 'quantity': 1})
    assert added.status_code == 201, added.text
    line_id = client.get('/api/v1/cart', headers=buyer).json()['items'][0]['id']
    payload = {'address_id': address.json()['id'], 'cart_item_ids': [line_id], 'payment_method': 'COD'}
    quote = client.post('/api/v1/checkout/quote', headers=buyer, json=payload)
    assert quote.status_code == 200, quote.text
    payload.update(expected_total=quote.json()['total_amount'], quote_token=quote.json()['quote_token'],
                   idempotency_key=str(uuid4()))
    return dict(admin=admin, seller=seller, buyer=buyer, outsider=outsider, shop_id=shop_id,
                category_id=category_id, product_id=product_id, variant_id=variant_id, payload=payload)


def assert_untouched(client, db, data):
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(Order)) == 0
    assert db.scalar(select(func.count()).select_from(Payment)) == 0
    stock = db.scalar(select(Inventory).where(Inventory.variant_id == UUID(data['variant_id'])))
    assert stock.quantity_reserved == 0
    assert stock.quantity_on_hand == 1
    assert len(client.get('/api/v1/cart', headers=data['buyer']).json()['items']) == 1


def test_old_cart_cannot_bypass_inactive_category(client, db, purchase):
    data = purchase
    category = db.get(Category, UUID(data['category_id']))
    category.is_active = False
    db.commit()
    assert client.get(f"/api/v1/products/{data['product_id']}").status_code == 404
    result = client.post('/api/v1/checkout', headers=data['buyer'], json=data['payload'])
    assert result.status_code == 409, result.text
    assert_untouched(client, db, data)
    category.is_active = True
    db.commit()
    assert client.post('/api/v1/checkout', headers=data['buyer'], json=data['payload']).status_code == 201


@pytest.mark.parametrize('new_price', ['250.00', '2.50', '0.00'])
def test_changed_price_requires_consent_before_any_mutation(client, db, purchase, new_price):
    data = purchase
    variant = db.get(ProductVariant, UUID(data['variant_id']))
    variant.price = Decimal(new_price)
    db.commit()
    result = client.post('/api/v1/checkout', headers=data['buyer'], json=data['payload'])
    assert result.status_code == 409, result.text
    assert 'prices changed' in result.json()['detail']
    assert_untouched(client, db, data)
    quote = client.post('/api/v1/checkout/quote', headers=data['buyer'], json=data['payload'])
    assert quote.status_code == 200, quote.text
    result = client.post('/api/v1/checkout', headers=data['buyer'], json={
        **data['payload'], 'expected_total': new_price, 'quote_token': quote.json()['quote_token']})
    assert result.status_code == 201, result.text
    assert Decimal(result.json()['total_amount']) == Decimal(new_price)


@pytest.mark.parametrize('expected', ['-1', '25.001', 'NaN', 'Infinity'])
def test_invalid_expected_amount_is_rejected(client, db, purchase, expected):
    response = client.post('/api/v1/checkout', headers=purchase['buyer'], json={**purchase['payload'], 'expected_total': expected})
    assert response.status_code == 422, response.text
    assert_untouched(client, db, purchase)


def test_shop_settings_vacation_persists_and_keeps_existing_orders_manageable(client, db, purchase):
    data = purchase
    url = f"/api/v1/seller/shops/{data['shop_id']}"
    assert client.patch(url, headers=data['outsider'], json={'is_on_vacation': True}).status_code == 403
    response = client.patch(url, headers=data['seller'], json={
        'name': 'Updated real shop', 'description': 'Saved on server', 'is_on_vacation': True,
    })
    assert response.status_code == 200, response.text
    stored = client.get('/api/v1/seller/shops', headers=data['seller']).json()[0]
    assert (stored['name'], stored['description'], stored['is_on_vacation']) == ('Updated real shop', 'Saved on server', True)
    assert client.post('/api/v1/checkout', headers=data['buyer'], json=data['payload']).status_code == 409
    assert_untouched(client, db, data)
    assert client.patch(url, headers=data['seller'], json={'is_on_vacation': False}).status_code == 200
    result = client.post('/api/v1/checkout', headers=data['buyer'], json=data['payload'])
    assert result.status_code == 201, result.text
    part_id = client.get(f"/api/v1/orders/{result.json()['id']}", headers=data['buyer']).json()['shop_orders'][0]['order']['id']
    assert client.patch(url, headers=data['seller'], json={'is_on_vacation': True}).status_code == 200
    assert client.post(f'/api/v1/seller/shop-orders/{part_id}/advance', headers=data['seller']).status_code == 200


def test_real_review_owned_hidden_listing_and_duplicate_guards(client, db, purchase):
    data = purchase
    order = client.post('/api/v1/checkout', headers=data['buyer'], json=data['payload']).json()
    part = client.get(f"/api/v1/orders/{order['id']}", headers=data['buyer']).json()['shop_orders'][0]
    payload = {'order_item_id': part['items'][0]['id'], 'rating': 4, 'comment': 'Real delivered item'}
    assert client.post('/api/v1/reviews', headers=data['buyer'], json=payload).status_code == 409
    for _ in range(3):
        assert client.post(f"/api/v1/seller/shop-orders/{part['order']['id']}/advance", headers=data['seller']).status_code == 200
    assert client.post(f"/api/v1/orders/shop-orders/{part['order']['id']}/received", headers=data['buyer']).status_code == 200
    assert client.post('/api/v1/reviews', headers=data['outsider'], json=payload).status_code == 409
    created = client.post('/api/v1/reviews', headers=data['buyer'], json=payload)
    assert created.status_code == 201, created.text
    review = created.json()
    assert client.get('/api/v1/reviews/me').status_code == 401
    assert client.get('/api/v1/reviews/me', headers=data['outsider']).json() == []
    assert client.get('/api/v1/reviews/me', headers=data['buyer']).json()[0]['id'] == review['id']
    public_reviews = client.get(f"/api/v1/reviews/product/{data['product_id']}")
    assert public_reviews.status_code == 200, public_reviews.text
    public_data = public_reviews.json()
    assert public_data['review_count'] == 1 and len(public_data['items']) == 1
    assert set(public_data['items'][0]) == {
        'id',
        'rating',
        'comment',
        'created_at',
        'seller_reply',
        'seller_replied_at',
    }
    assert 'user_id' not in str(public_data) and 'order_item_id' not in str(public_data)
    row = db.get(ProductReview, UUID(review['id']))
    row.status = 'hidden'
    db.commit()
    hidden_reviews = client.get(f"/api/v1/reviews/product/{data['product_id']}").json()
    assert hidden_reviews['review_count'] == 0
    assert hidden_reviews['items'] == []
    assert hidden_reviews['total'] == 0
    assert hidden_reviews['total_pages'] == 0
    assert client.get('/api/v1/reviews/me', headers=data['buyer']).json()[0]['id'] == review['id']
    assert client.post('/api/v1/reviews', headers=data['buyer'], json=payload).status_code == 409
