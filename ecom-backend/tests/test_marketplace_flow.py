from uuid import UUID
from sqlalchemy import select
from app.modules.access.models import Role, UserRole
from app.modules.users.user_models import User
from app.modules.inventory.models import Inventory
from app.modules.catalog.models import ProductVariant


def register_and_login(client, email: str):
    password = 'correct-horse-battery'
    r = client.post('/api/v1/auth/register', json={
        'email': email, 'full_name': 'Test Person', 'password': password,
    })
    assert r.status_code == 201, r.text
    token = client.post('/api/v1/auth/login', json={'email': email, 'password': password}).json()['access_token']
    return r.json()['id'], {'Authorization': f'Bearer {token}'}


def test_seller_admin_customer_end_to_end(client, db):
    admin_id, admin = register_and_login(client, 'admin@example.com')
    seller_id, seller = register_and_login(client, 'seller@example.com')
    customer_id, customer = register_and_login(client, 'buyer@example.com')
    outsider_id, outsider = register_and_login(client, 'outsider@example.com')
    role = Role(code='ADMIN', name='Admin')
    db.add(role)
    db.flush()
    db.add(UserRole(user_id=UUID(admin_id), role_id=role.id))
    db.commit()

    pending = client.post('/api/v1/seller-applications', headers=seller, json={
        'shop_name': 'NAOH Shop', 'slug': 'naoh-shop', 'business_type': 'individual',
    })
    assert pending.status_code == 201, pending.text
    app_id = pending.json()['id']
    assert client.post(f'/api/v1/admin/seller-applications/{app_id}/approve', headers=outsider).status_code == 403
    shop_r = client.post(f'/api/v1/admin/seller-applications/{app_id}/approve', headers=admin)
    assert shop_r.status_code == 200, shop_r.text
    shop_id = shop_r.json()['id']
    category = client.post('/api/v1/admin/categories', headers=admin, json={
        'name': 'T shirts', 'slug': 't-shirts'
    })
    assert category.status_code == 201, category.text
    category_id = category.json()['id']
    product_r = client.post('/api/v1/seller/products', headers=seller, json={
        'shop_id': shop_id, 'category_id': category_id, 'name': 'Basic T shirt', 'slug': 'basic-t-shirt'
    })
    assert product_r.status_code == 201, product_r.text
    product_id = product_r.json()['id']
    assert client.get(f'/api/v1/products/{product_id}').status_code == 404
    assert client.post('/api/v1/seller/products', headers=outsider, json={
        'shop_id': shop_id, 'category_id': category_id, 'name': 'Stolen shirt', 'slug': 'stolen-shirt'
    }).status_code == 403
    variant_r = client.post(f'/api/v1/seller/products/{product_id}/variants', headers=seller, json={
        'sku': 'SHIRT-BLACK-M', 'price': '150000.00', 'attributes': {'color':'Black','size':'M'}, 'stock': 2
    })
    assert variant_r.status_code == 201, variant_r.text
    sku_id = variant_r.json()['id']
    assert client.post(f'/api/v1/seller/products/{product_id}/submit', headers=seller).status_code == 200
    assert client.get(f'/api/v1/products/{product_id}').status_code == 404
    assert client.post(f'/api/v1/admin/products/{product_id}/moderate', headers=outsider,
                       json={'decision': 'approved'}).status_code == 403
    assert client.post(f'/api/v1/admin/products/{product_id}/moderate', headers=admin,
                       json={'decision': 'approved'}).status_code == 200
    assert client.get(f'/api/v1/products/{product_id}').status_code == 200

    address_r = client.post('/api/v1/users/me/addresses', headers=customer, json={
        'recipient_name': 'Buyer', 'recipient_phone': '0901234567', 'province': 'HCM',
        'district': '1', 'ward': 'A', 'address_line': '123 Street', 'is_default': True
    })
    assert address_r.status_code == 201, address_r.text
    address_id = address_r.json()['id']
    assert client.post('/api/v1/cart/items', headers=customer, json={
        'variant_id': sku_id, 'quantity': 2
    }).status_code == 201
    no_payment = client.post('/api/v1/checkout', headers=customer, json={
        'address_id': address_id, 'payment_method': 'VNPAY'
    })
    assert no_payment.status_code == 409
    checkout = client.post('/api/v1/checkout', headers=customer, json={
        'address_id': address_id, 'payment_method': 'COD'
    })
    assert checkout.status_code == 201, checkout.text
    assert checkout.json()['total_amount'] == '300000.00'
    order_id = checkout.json()['id']
    detail = client.get(f'/api/v1/orders/{order_id}', headers=customer)
    assert detail.status_code == 200, detail.text
    part_id = detail.json()['shop_orders'][0]['order']['id']
    assert client.get(f'/api/v1/orders/{order_id}', headers=outsider).status_code == 404
    assert client.post('/api/v1/cart/items', headers=outsider, json={
        'variant_id': sku_id, 'quantity': 1
    }).status_code == 201
    assert client.post('/api/v1/checkout', headers=outsider, json={
        'address_id': address_id, 'payment_method': 'COD'
    }).status_code == 404

    stock = db.scalar(select(Inventory).where(Inventory.variant_id == UUID(sku_id)))
    db.refresh(stock)
    assert stock.quantity_reserved == 2
    assert client.post(f'/api/v1/seller/shop-orders/{part_id}/advance', headers=outsider).status_code == 403
    for expected in ['CONFIRMED', 'PROCESSING', 'SHIPPED']:
        r = client.post(f'/api/v1/seller/shop-orders/{part_id}/advance', headers=seller)
        assert r.status_code == 200, r.text
        assert r.json()['status'] == expected
    db.refresh(stock)
    assert stock.quantity_reserved == 0 and stock.quantity_on_hand == 0
    assert client.post(f'/api/v1/orders/shop-orders/{part_id}/cancel', headers=customer).status_code == 409
    delivered = client.post(f'/api/v1/orders/shop-orders/{part_id}/received', headers=customer)
    assert delivered.status_code == 200
    assert delivered.json()['status'] == 'DELIVERED'
    review = client.post('/api/v1/reviews', headers=customer, json={
        'order_item_id': detail.json()['shop_orders'][0]['items'][0]['id'],
        'rating': 5, 'comment': 'Great shirt'
    })
    assert review.status_code == 201, review.text
    assert len(client.get(f'/api/v1/reviews/product/{product_id}').json()) == 1


def test_cancel_releases_inventory(client, db):
    admin_id, admin = register_and_login(client, 'admin2@example.com')
    seller_id, seller = register_and_login(client, 'seller2@example.com')
    customer_id, customer = register_and_login(client, 'customer2@example.com')
    role = Role(code='ADMIN', name='Admin')
    db.add(role); db.flush(); db.add(UserRole(user_id=UUID(admin_id), role_id=role.id)); db.commit()
    application = client.post('/api/v1/seller-applications', headers=seller, json={
        'shop_name': 'Another Shop', 'slug': 'another-shop', 'business_type': 'company'
    }).json()
    shop = client.post(f"/api/v1/admin/seller-applications/{application['id']}/approve", headers=admin).json()
    category = client.post('/api/v1/admin/categories', headers=admin, json={'name':'Shirts','slug':'shirts'}).json()
    product = client.post('/api/v1/seller/products', headers=seller, json={
        'shop_id':shop['id'], 'category_id': category['id'], 'name':'White Shirt', 'slug':'white-shirt'
    }).json()
    variant = client.post(f"/api/v1/seller/products/{product['id']}/variants", headers=seller,
        json={'sku':'WHITE-M', 'price':'100.00','stock':3}).json()
    client.post(f"/api/v1/seller/products/{product['id']}/submit", headers=seller)
    client.post(f"/api/v1/admin/products/{product['id']}/moderate", headers=admin, json={'decision':'approved'})
    address = client.post('/api/v1/users/me/addresses', headers=customer, json={
        'recipient_name':'Buyer', 'recipient_phone':'0900000000', 'province':'HCM',
        'district':'1','ward':'A', 'address_line':'123 Street'
    }).json()
    client.post('/api/v1/cart/items', headers=customer, json={'variant_id':variant['id'],'quantity':2})
    order = client.post('/api/v1/checkout', headers=customer, json={'address_id':address['id']}).json()
    part_id = client.get(f"/api/v1/orders/{order['id']}", headers=customer).json()['shop_orders'][0]['order']['id']
    cancelled = client.post(f'/api/v1/orders/shop-orders/{part_id}/cancel', headers=customer)
    assert cancelled.status_code == 200, cancelled.text
    inv = db.scalar(select(Inventory).where(Inventory.variant_id == UUID(variant['id'])))
    db.refresh(inv)
    assert inv.quantity_on_hand == 3 and inv.quantity_reserved == 0
