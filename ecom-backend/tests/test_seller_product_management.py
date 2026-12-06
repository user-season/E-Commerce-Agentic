"""Seller product reload and stock-adjustment audit regressions (SQLite only)."""
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.api.deps import current_user
from app.main import app
from app.modules.admin.models import AuditLog
from app.modules.catalog.models import (
    Category, Product, ProductImage, ProductModeration, ProductVariant,
)
from app.modules.inventory.models import Inventory, InventoryMovement
from app.modules.sellers.seller_models import Shop, ShopMember
from app.modules.users.user_models import User


@pytest.fixture
def seller_catalog(db):
    users = {
        name: User(email=f'{name}@seller-product-test.example', full_name=name, password_hash='unused')
        for name in ('owner', 'member', 'outsider')
    }
    db.add_all(users.values())
    category = Category(name='Clothing', slug='seller-clothing')
    db.add(category)
    db.flush()
    shop = Shop(owner_id=users['owner'].id, name='Seller Shop', slug='seller-product-shop')
    db.add(shop)
    db.flush()
    member = ShopMember(shop_id=shop.id, user_id=users['member'].id)
    product = Product(
        shop_id=shop.id, category_id=category.id, name='Seller Shirt',
        slug='seller-shirt', description='Private draft description', status='draft',
    )
    db.add_all([member, product])
    db.flush()
    variant = ProductVariant(
        product_id=product.id, sku='SHIRT-M', price=Decimal('125000.00'),
        attributes={'size': 'M'}, is_active=True,
    )
    inactive = ProductVariant(
        product_id=product.id, sku='SHIRT-INACTIVE', price=Decimal('100000.00'),
        attributes={'size': 'XS'}, is_active=False,
    )
    db.add_all([variant, inactive])
    db.flush()
    inventory = Inventory(variant_id=variant.id, quantity_on_hand=9, quantity_reserved=3)
    images = [
        ProductImage(product_id=product.id, variant_id=variant.id, url='https://example.com/second.jpg', sort_order=2),
        ProductImage(product_id=product.id, url='https://example.com/first.jpg', sort_order=0),
    ]
    db.add_all([inventory, *images])
    db.commit()
    yield {
        **users, 'shop': shop, 'product': product, 'variant': variant,
        'inactive': inactive, 'inventory': inventory, 'member_record': member,
    }
    app.dependency_overrides.pop(current_user, None)


def as_user(user):
    app.dependency_overrides[current_user] = lambda: user


@pytest.mark.parametrize('status', ['draft', 'rejected', 'pending', 'approved'])
@pytest.mark.parametrize('actor', ['owner', 'member'])
def test_seller_detail_reloads_all_variants_images_stock_and_metadata(client, db, seller_catalog, status, actor):
    data = seller_catalog
    product = data['product']
    product.status = status
    db.add_all([
        ProductModeration(
            product_id=product.id, moderator_id=data['owner'].id, decision='rejected',
            reason='Old reason', created_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        ),
        ProductModeration(
            product_id=product.id, moderator_id=data['owner'].id, decision='rejected',
            reason='Add clearer product images', created_at=datetime(2025, 1, 2, tzinfo=timezone.utc),
        ),
    ])
    db.commit()
    as_user(data[actor])

    response = client.get(f'/api/v1/seller/products/{product.id}')
    assert response.status_code == 200, response.text
    body = response.json()
    assert body['id'] == str(product.id)
    assert body['shop_id'] == str(data['shop'].id)
    assert body['category_id'] == str(product.category_id)
    assert body['brand_id'] is None
    assert body['name'] == product.name
    assert body['slug'] == product.slug
    assert body['description'] == product.description
    assert body['status'] == status
    assert body['rejection_reason'] == ('Add clearer product images' if status == 'rejected' else None)
    variants = {row['id']: row for row in body['variants']}
    assert len(variants) == 2
    assert variants[str(data['variant'].id)] == {
        'id': str(data['variant'].id), 'product_id': str(product.id),
        'sku': 'SHIRT-M', 'price': '125000.00', 'attributes': {'size': 'M'},
        'is_active': True, 'quantity_on_hand': 9, 'quantity_reserved': 3,
        'available_quantity': 6,
    }
    assert variants[str(data['inactive'].id)]['is_active'] is False
    assert variants[str(data['inactive'].id)]['quantity_on_hand'] == 0
    assert variants[str(data['inactive'].id)]['quantity_reserved'] == 0
    assert variants[str(data['inactive'].id)]['available_quantity'] == 0
    assert [image['sort_order'] for image in body['images']] == [0, 2]
    assert all(image['product_id'] == str(product.id) for image in body['images'])
    assert body['images'][1]['variant_id'] == str(data['variant'].id)
    assert body['images'][0]['url'] == 'https://example.com/first.jpg'
    assert body['images'][0]['id']

    if status in ('draft', 'rejected', 'pending'):
        assert client.get(f'/api/v1/products/{product.id}').status_code == 404
        assert client.get(f'/api/v1/products/{product.id}/variants').status_code == 404
        assert client.get('/api/v1/products').json()['items'] == []


def test_seller_detail_requires_shop_access_and_authentication(client, db, seller_catalog):
    data = seller_catalog
    url = f"/api/v1/seller/products/{data['product'].id}"
    assert client.get(url).status_code == 401
    as_user(data['outsider'])
    assert client.get(url).status_code == 403
    as_user(data['member'])
    data['member_record'].status = 'inactive'
    db.commit()
    assert client.get(url).status_code == 403
    as_user(data['owner'])
    assert client.get(f'/api/v1/seller/products/{uuid4()}').status_code == 404


def test_empty_draft_detail_remains_editable_without_public_visibility(client, db, seller_catalog):
    data = seller_catalog
    empty = Product(
        shop_id=data['shop'].id, category_id=data['product'].category_id,
        name='Empty draft', slug='empty-draft', status='draft',
    )
    db.add(empty)
    db.commit()
    as_user(data['owner'])
    response = client.get(f'/api/v1/seller/products/{empty.id}')
    assert response.status_code == 200, response.text
    assert response.json()['variants'] == []
    assert response.json()['images'] == []
    assert response.json()['rejection_reason'] is None
    assert client.get(f'/api/v1/products/{empty.id}').status_code == 404


@pytest.mark.parametrize('actor', ['owner', 'member'])
def test_stock_adjustment_persists_reason_linked_to_movement(client, db, seller_catalog, actor):
    data = seller_catalog
    as_user(data[actor])
    response = client.post(
        f"/api/v1/seller/inventory/{data['variant'].id}/adjust",
        json={'delta': -2, 'reason': 'Damaged items removed'},
    )
    assert response.status_code == 200, response.text
    assert response.json()['quantity_on_hand'] == 7
    assert response.json()['quantity_reserved'] == 3
    db.expire_all()
    movement = db.scalar(select(InventoryMovement).where(InventoryMovement.variant_id == data['variant'].id))
    assert movement.movement_type == 'ADJUSTMENT'
    assert movement.quantity_delta == -2
    event = db.scalar(select(AuditLog).where(AuditLog.entity_id == movement.id))
    assert event.action == 'inventory.adjusted'
    assert event.entity_type == 'inventory_movement'
    assert event.actor_id == data[actor].id
    assert event.detail == {
        'variant_id': str(data['variant'].id), 'shop_id': str(data['shop'].id),
        'delta': -2, 'reason': 'Damaged items removed',
    }


@pytest.mark.parametrize('failure', ['outsider', 'reserved', 'invalid_reason'])
def test_failed_stock_adjustment_creates_no_movement_or_audit(client, db, seller_catalog, failure):
    data = seller_catalog
    as_user(data['outsider'] if failure == 'outsider' else data['owner'])
    payload = {'delta': -7 if failure == 'reserved' else 1, 'reason': 'Restock count'}
    if failure == 'invalid_reason':
        payload['reason'] = 'x'
    response = client.post(f"/api/v1/seller/inventory/{data['variant'].id}/adjust", json=payload)
    assert response.status_code == {'outsider': 403, 'reserved': 409, 'invalid_reason': 422}[failure]
    db.expire_all()
    assert data['inventory'].quantity_on_hand == 9
    assert db.scalar(select(InventoryMovement.id)) is None
    assert db.scalar(select(AuditLog.id)) is None


def test_editing_approved_product_variant_and_image_transitions_to_pending(client, db, seller_catalog):
    data = seller_catalog
    product = data['product']
    product.status = 'approved'
    db.commit()
    as_user(data['owner'])

    # Metadata update moves approved product to pending
    meta_resp = client.patch(
        f"/api/v1/seller/products/{product.id}",
        json={'name': 'Updated Approved Shirt', 'description': 'New specs'},
    )
    assert meta_resp.status_code == 200, meta_resp.text
    assert meta_resp.json()['status'] == 'pending'
    assert meta_resp.json()['name'] == 'Updated Approved Shirt'

    # While pending, further edits are locked
    locked_resp = client.patch(
        f"/api/v1/seller/products/{product.id}",
        json={'name': 'Should Be Locked'},
    )
    assert locked_resp.status_code == 409

    # Re-approve then test variant price/attributes edit -> pending
    product.status = 'approved'
    db.commit()
    variant_resp = client.patch(
        f"/api/v1/seller/products/{product.id}/variants/{data['variant'].id}",
        json={'price': '145000.00', 'attributes': {'size': 'L'}},
    )
    assert variant_resp.status_code == 200, variant_resp.text
    assert variant_resp.json()['price'] == '145000.00'
    assert variant_resp.json()['attributes'] == {'size': 'L'}
    db.expire_all()
    assert db.get(Product, product.id).status == 'pending'

    # Re-approve then test image delete -> pending
    product = db.get(Product, product.id)
    product.status = 'approved'
    db.commit()
    first_image = db.scalar(select(ProductImage).where(ProductImage.product_id == product.id))
    delete_img_resp = client.delete(
        f"/api/v1/seller/products/{product.id}/images/{first_image.id}",
    )
    assert delete_img_resp.status_code == 204
    db.expire_all()
    assert db.get(Product, product.id).status == 'pending'
