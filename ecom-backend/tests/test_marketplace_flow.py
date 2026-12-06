from uuid import UUID
from sqlalchemy import select
from app.modules.access.models import Role, UserRole
from app.modules.inventory.models import Inventory
from app.modules.catalog.models import Category, ProductVariant
from app.main import app as fastapi_app
from tests.checkout_helpers import checkout_request


def register_and_login(client, email: str):
    password = 'correct-horse-battery'
    r = client.post('/api/v1/auth/register', json={
        'email': email, 'full_name': 'Test Person', 'password': password,
    })
    assert r.status_code == 201, r.text
    token = client.post('/api/v1/auth/login', json={'email': email, 'password': password}).json()['access_token']
    return r.json()['id'], {'Authorization': f'Bearer {token}'}


def test_api_router_exposes_core_marketplace_groups():
    paths = fastapi_app.openapi()["paths"]
    expected = (
        "/api/v1/users/me/addresses",
        "/api/v1/seller-applications",
        "/api/v1/products",
        "/api/v1/cart/items",
        "/api/v1/checkout",
        "/api/v1/orders",
        "/api/v1/reviews",
        "/api/v1/admin/dashboard",
    )
    assert all(path in paths for path in expected)


def test_category_slug_over_database_limit_is_rejected(client, db):
    _, admin = register_and_login(client, 'category-slug-admin@example.com')
    role = Role(code='ADMIN', name='Admin')
    db.add(role)
    db.flush()
    from app.modules.users.user_models import User
    user = db.scalar(select(User).where(User.email == 'category-slug-admin@example.com'))
    db.add(UserRole(user_id=user.id, role_id=role.id))
    db.commit()

    response = client.post('/api/v1/admin/categories', headers=admin, json={
        'name': 'Long slug category', 'slug': 'a' * 181,
    })
    assert response.status_code == 422, response.text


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
    assert pending.json()['applicant_id'] == seller_id
    assert pending.json()['status'] == 'pending'
    assert pending.json()['slug'] == 'naoh-shop'
    assert client.get('/api/v1/seller-applications/me', headers=seller).json()[0]['id'] == pending.json()['id']
    assert client.post('/api/v1/seller-applications', headers=seller, json={
        'shop_name': 'Another shop', 'slug': 'another-shop', 'business_type': 'company',
    }).status_code == 409
    app_id = pending.json()['id']
    assert client.post(f'/api/v1/admin/seller-applications/{app_id}/approve', headers=outsider).status_code == 403
    rejected = client.post('/api/v1/seller-applications', headers=customer, json={
        'shop_name': 'Rejected Shop', 'slug': 'rejected-shop', 'business_type': 'individual',
    })
    assert rejected.status_code == 201, rejected.text
    reject_response = client.post(
        f"/api/v1/admin/seller-applications/{rejected.json()['id']}/reject",
        headers=admin, json={'reason': 'Missing business documents'},
    )
    assert reject_response.status_code == 200, reject_response.text
    assert reject_response.json()['status'] == 'rejected'
    assert client.post(
        f"/api/v1/admin/seller-applications/{rejected.json()['id']}/reject",
        headers=admin, json={'reason': 'Duplicate review'},
    ).status_code == 409
    shop_r = client.post(f'/api/v1/admin/seller-applications/{app_id}/approve', headers=admin)
    assert shop_r.status_code == 200, shop_r.text
    shop_id = shop_r.json()['id']
    conversation = client.post(f'/api/v1/shops/{shop_id}/messages/conversations', headers=customer)
    assert conversation.status_code == 200, conversation.text
    conversation_id = conversation.json()['id']
    sent_customer = client.post(f'/api/v1/messages/conversations/{conversation_id}/messages', headers=customer,
                                json={'body': 'Tư vấn sản phẩm giúp tôi'})
    assert sent_customer.status_code == 201, sent_customer.text
    customer_inbox = client.get('/api/v1/messages/conversations', headers=customer)
    assert customer_inbox.status_code == 200
    assert customer_inbox.json()[0]['messages'][0]['body'] == 'Tư vấn sản phẩm giúp tôi'
    seller_inbox = client.get(f'/api/v1/seller/shops/{shop_id}/messages/conversations', headers=seller)
    assert seller_inbox.status_code == 200, seller_inbox.text
    assert seller_inbox.json()[0]['customer_email'] == 'buyer@example.com'
    seller_reply = client.post(f'/api/v1/messages/conversations/{conversation_id}/messages', headers=seller,
                               json={'body': 'Chào bạn, shop sẵn sàng hỗ trợ'})
    assert seller_reply.status_code == 201, seller_reply.text
    assert client.get('/api/v1/messages/conversations', headers=outsider).json() == []
    assert client.get(f'/api/v1/seller/shops/{shop_id}/messages/conversations', headers=outsider).status_code == 403
    assert len(client.get('/api/v1/messages/conversations', headers=customer).json()[0]['messages']) == 2

    category = client.post('/api/v1/admin/categories', headers=admin, json={
        'name': 'T shirts', 'slug': 't-shirts'
    })
    assert category.status_code == 201, category.text
    category_id = category.json()['id']
    inactive_category = client.post('/api/v1/admin/categories', headers=admin, json={
        'name': 'Archived shirts', 'slug': 'archived-shirts'
    })
    assert inactive_category.status_code == 201, inactive_category.text
    inactive_category_id = UUID(inactive_category.json()['id'])
    inactive_category_row = db.get(Category, inactive_category_id)
    inactive_category_row.is_active = False
    db.commit()
    inactive_create = client.post('/api/v1/seller/products', headers=seller, json={
        'shop_id': shop_id, 'category_id': str(inactive_category_id),
        'name': 'Archived shirt', 'slug': 'archived-shirt'
    })
    assert inactive_create.status_code == 409, inactive_create.text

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
    second_variant = client.post(f'/api/v1/seller/products/{product_id}/variants', headers=seller, json={
        'sku': 'SHIRT-WHITE-L', 'price': '175000.00', 'attributes': {'color':'White','size':'L'}, 'stock': 1
    })
    assert second_variant.status_code == 201, second_variant.text
    assert client.post(f'/api/v1/seller/products/{product_id}/submit', headers=seller).status_code == 200
    assert client.get(f'/api/v1/products/{product_id}').status_code == 404
    assert client.post(f'/api/v1/admin/products/{product_id}/moderate', headers=outsider,
                       json={'decision': 'approved'}).status_code == 403
    assert client.post(f'/api/v1/admin/products/{product_id}/moderate', headers=admin,
                       json={'decision': 'approved'}).status_code == 200
    listing = client.get('/api/v1/products?page=1&page_size=1')
    assert listing.status_code == 200, listing.text
    listing_page = listing.json()
    assert listing_page['total'] == 1
    assert listing_page['total_pages'] == 1
    assert len(listing_page['items']) == 1
    assert listing_page['items'][0]['selected_variant']['id'] == sku_id
    assert listing_page['items'][0]['selected_variant']['available_quantity'] == 2
    assert client.get('/api/v1/products?page=2&page_size=1').json()['items'] == []
    assert client.get('/api/v1/products?page=2&page_size=1').json()['total'] == 1
    detail_response = client.get(f'/api/v1/products/{product_id}')
    assert detail_response.status_code == 200
    assert detail_response.json()['variants'][0]['available_quantity'] == 2

    active_category = db.get(Category, UUID(category_id))
    active_category.is_active = False
    db.commit()
    inactive_listing = client.get('/api/v1/products?page=1&page_size=1')
    assert inactive_listing.status_code == 200, inactive_listing.text
    assert inactive_listing.json()['items'] == []
    assert inactive_listing.json()['total'] == 0
    assert client.get(f'/api/v1/products/{product_id}').status_code == 404

    address_r = client.post('/api/v1/users/me/addresses', headers=customer, json={
        'recipient_name': 'Buyer', 'recipient_phone': '0901234567', 'province': 'HCM',
        'district': '1', 'ward': 'A', 'address_line': '123 Street', 'is_default': True
    })
    assert address_r.status_code == 201, address_r.text
    address_id = address_r.json()['id']
    # An inactive category must block adding a new cart line, not only public reads.
    assert client.post('/api/v1/cart/items', headers=customer, json={
        'variant_id': sku_id, 'quantity': 2
    }).status_code == 409
    active_category.is_active = True
    db.commit()
    assert client.post('/api/v1/cart/items', headers=customer, json={
        'variant_id': sku_id, 'quantity': 2
    }).status_code == 201
    assert client.post('/api/v1/cart/items', headers=customer, json={
        'variant_id': second_variant.json()['id'], 'quantity': 1
    }).status_code == 201
    cart_line = client.get('/api/v1/cart', headers=customer)
    assert cart_line.status_code == 200, cart_line.text
    assert len(cart_line.json()['items']) == 2
    selected_cart_line = next(item for item in cart_line.json()['items'] if item['variant_id'] == sku_id)
    assert selected_cart_line['product_id'] == product_id
    assert selected_cart_line['shop_id'] == shop_id
    assert selected_cart_line['available_quantity'] == 2
    no_payment = checkout_request(client, headers=customer, json={
        'address_id': address_id, 'payment_method': 'VNPAY'
    })
    assert no_payment.status_code == 409
    selected_item_id = selected_cart_line['id']
    unselected_item_id = next(item['id'] for item in cart_line.json()['items'] if item['variant_id'] != sku_id)
    assert checkout_request(client, headers=customer, json={
        'address_id': address_id, 'payment_method': 'COD', 'cart_item_ids': ['00000000-0000-0000-0000-000000000001']
    }).status_code == 409
    checkout = checkout_request(client, headers=customer, json={
        'address_id': address_id, 'payment_method': 'COD', 'cart_item_ids': [selected_item_id]
    })
    assert checkout.status_code == 201, checkout.text
    assert checkout.json()['total_amount'] == '300000.00'
    remaining_cart = client.get('/api/v1/cart', headers=customer)
    assert remaining_cart.status_code == 200, remaining_cart.text
    assert len(remaining_cart.json()['items']) == 1
    assert remaining_cart.json()['items'][0]['id'] == unselected_item_id
    order_id = checkout.json()['id']
    order_summaries = client.get('/api/v1/orders?page=1&page_size=1', headers=customer)
    assert order_summaries.status_code == 200, order_summaries.text
    customer_page = order_summaries.json()
    assert customer_page['total'] == 1
    assert customer_page['total_pages'] == 1
    assert len(customer_page['items']) == 1
    assert client.get('/api/v1/orders?page=2&page_size=1', headers=customer).json()['items'] == []
    assert client.get('/api/v1/orders?page=0', headers=customer).status_code == 422
    summary = next(item for item in customer_page['items'] if item['id'] == order_id)
    assert client.get('/api/v1/orders', headers=outsider).json()['items'] == []
    review_candidates = client.get('/api/v1/reviews/candidates', headers=customer)
    assert review_candidates.status_code == 200, review_candidates.text
    assert review_candidates.json()['items'] == []
    assert client.get('/api/v1/reviews/candidates', headers=outsider).json()['items'] == []
    assert client.get('/api/v1/seller/shops/{shop_id}/orders?page=1&page_size=1'.format(shop_id=shop_id), headers=seller).status_code == 200
    assert client.get('/api/v1/seller/shops/{shop_id}/orders?page=0'.format(shop_id=shop_id), headers=seller).status_code == 422
    seller_page = client.get(f'/api/v1/seller/shops/{shop_id}/orders?page=1&page_size=1', headers=seller).json()
    assert seller_page['total'] == 1
    assert seller_page['total_pages'] == 1
    assert len(seller_page['items']) == 1
    assert client.get(f'/api/v1/seller/shops/{shop_id}/orders', headers=outsider).status_code == 403
    summary = next(item for item in customer_page['items'] if item['id'] == order_id)
    assert summary['items'][0]['product_id'] == product_id
    assert summary['items'][0]['product_name'] == 'Basic T shirt'
    assert summary['items'][0]['sku_snapshot'] == 'SHIRT-BLACK-M'
    assert summary['items'][0]['quantity'] == 2
    assert summary['items'][0]['shop_id'] == shop_id
    assert summary['items'][0]['shop_name'] == 'NAOH Shop'

    detail = client.get(f'/api/v1/orders/{order_id}', headers=customer)
    assert detail.status_code == 200, detail.text
    assert detail.json()['shop_orders'][0]['shop_name'] == 'NAOH Shop'
    assert detail.json()['shop_orders'][0]['items'][0]['product_id'] == product_id
    part_id = detail.json()['shop_orders'][0]['order']['id']
    seller_orders = client.get(f'/api/v1/seller/shops/{shop_id}/orders?page=1&page_size=1', headers=seller)
    assert seller_orders.status_code == 200, seller_orders.text
    seller_order = next(row for row in seller_orders.json()['items'] if row['id'] == part_id)
    assert seller_order['order_number'] == detail.json()['order']['order_number']
    assert seller_order['customer_name'] == 'Test Person'
    assert seller_order['customer_email'] == 'buyer@example.com'
    assert seller_order['shipping_address']['recipient_name'] == 'Buyer'
    assert seller_order['items'][0]['product_name'] == 'Basic T shirt'
    assert seller_order['items'][0]['sku_snapshot'] == 'SHIRT-BLACK-M'
    assert client.get(f'/api/v1/seller/shops/{shop_id}/orders', headers=outsider).status_code == 403
    assert client.get(f'/api/v1/orders/{order_id}', headers=outsider).status_code == 404
    assert client.post('/api/v1/cart/items', headers=outsider, json={
        'variant_id': sku_id, 'quantity': 1
    }).status_code == 201
    assert checkout_request(client, headers=outsider, json={
        'address_id': address_id, 'payment_method': 'COD'
    }).status_code == 404

    stock = db.scalar(select(Inventory).where(Inventory.variant_id == UUID(sku_id)))
    db.refresh(stock)
    assert stock.quantity_reserved == 2
    assert client.post(f'/api/v1/seller/shop-orders/{part_id}/advance', headers=outsider).status_code == 403
    assert client.post(f'/api/v1/seller/shop-orders/{part_id}/cancel', headers=outsider).status_code == 403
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
    candidates = client.get('/api/v1/reviews/candidates', headers=customer).json()
    assert [item['id'] for item in candidates['items']] == [detail.json()['shop_orders'][0]['items'][0]['id']]
    assert client.get('/api/v1/reviews/candidates', headers=outsider).json()['items'] == []
    review = client.post('/api/v1/reviews', headers=customer, json={
        'order_item_id': detail.json()['shop_orders'][0]['items'][0]['id'],
        'rating': 5, 'comment': 'Great shirt'
    })
    assert review.status_code == 201, review.text
    assert client.get('/api/v1/reviews/candidates', headers=customer).json()['items'] == []
    public_reviews = client.get(f'/api/v1/reviews/product/{product_id}').json()
    assert public_reviews['review_count'] == 1
    assert len(public_reviews['items']) == 1
    assert set(public_reviews['items'][0]) == {
        'id',
        'rating',
        'comment',
        'created_at',
        'seller_reply',
        'seller_replied_at',
    }


def test_seller_can_cancel_before_shipment_and_releases_inventory(client, db):
    admin_id, admin = register_and_login(client, 'seller-cancel-admin@example.com')
    seller_id, seller = register_and_login(client, 'seller-cancel-seller@example.com')
    customer_id, customer = register_and_login(client, 'seller-cancel-customer@example.com')
    role = Role(code='ADMIN', name='Admin')
    db.add(role); db.flush(); db.add(UserRole(user_id=UUID(admin_id), role_id=role.id)); db.commit()
    application = client.post('/api/v1/seller-applications', headers=seller, json={
        'shop_name': 'Cancel Shop', 'slug': 'seller-cancel-shop', 'business_type': 'individual'
    }).json()
    shop = client.post(f"/api/v1/admin/seller-applications/{application['id']}/approve", headers=admin).json()
    category = client.post('/api/v1/admin/categories', headers=admin, json={'name': 'Cancel Category', 'slug': 'seller-cancel-category'}).json()
    product = client.post('/api/v1/seller/products', headers=seller, json={
        'shop_id': shop['id'], 'category_id': category['id'], 'name': 'Cancel Product', 'slug': 'seller-cancel-product'
    }).json()
    variant = client.post(f"/api/v1/seller/products/{product['id']}/variants", headers=seller,
        json={'sku': 'CANCEL-SKU', 'price': '100.00', 'stock': 3}).json()
    client.post(f"/api/v1/seller/products/{product['id']}/submit", headers=seller)
    client.post(f"/api/v1/admin/products/{product['id']}/moderate", headers=admin, json={'decision': 'approved'})
    address = client.post('/api/v1/users/me/addresses', headers=customer, json={
        'recipient_name': 'Buyer', 'recipient_phone': '0900000000', 'province': 'HCM',
        'district': '1', 'ward': 'A', 'address_line': '123 Street'
    }).json()
    client.post('/api/v1/cart/items', headers=customer, json={'variant_id': variant['id'], 'quantity': 2})
    order = checkout_request(client, headers=customer, json={'address_id': address['id']}).json()
    part_id = client.get(f"/api/v1/orders/{order['id']}", headers=customer).json()['shop_orders'][0]['order']['id']

    cancelled = client.post(f'/api/v1/seller/shop-orders/{part_id}/cancel', headers=seller)
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()['status'] == 'CANCELLED'
    stock = db.scalar(select(Inventory).where(Inventory.variant_id == UUID(variant['id'])))
    db.refresh(stock)
    assert stock.quantity_on_hand == 3 and stock.quantity_reserved == 0
    assert client.post(f'/api/v1/seller/shop-orders/{part_id}/cancel', headers=seller).status_code == 409
    assert client.post(f'/api/v1/seller/shop-orders/{part_id}/advance', headers=seller).status_code == 409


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
    order = checkout_request(client, headers=customer, json={'address_id':address['id']}).json()
    part_id = client.get(f"/api/v1/orders/{order['id']}", headers=customer).json()['shop_orders'][0]['order']['id']
    cancelled = client.post(f'/api/v1/orders/shop-orders/{part_id}/cancel', headers=customer)
    assert cancelled.status_code == 200, cancelled.text
    inv = db.scalar(select(Inventory).where(Inventory.variant_id == UUID(variant['id'])))
    db.refresh(inv)
    assert inv.quantity_on_hand == 3 and inv.quantity_reserved == 0


def create_seller_shop(client, db, suffix: str):
    admin_id, admin = register_and_login(client, f'category-admin-{suffix}@example.com')
    _, seller = register_and_login(client, f'category-seller-{suffix}@example.com')
    role = Role(code='ADMIN', name='Admin')
    db.add(role)
    db.flush()
    db.add(UserRole(user_id=UUID(admin_id), role_id=role.id))
    db.commit()

    application = client.post('/api/v1/seller-applications', headers=seller, json={
        'shop_name': f'Category Shop {suffix}', 'slug': f'category-shop-{suffix}',
        'business_type': 'individual',
    })
    assert application.status_code == 201, application.text
    shop = client.post(
        f"/api/v1/admin/seller-applications/{application.json()['id']}/approve",
        headers=admin,
    )
    assert shop.status_code == 200, shop.text
    return admin, seller, shop.json()['id']


def create_approved_category_product(client, admin, seller, shop_id, slug: str):
    category = client.post('/api/v1/admin/categories', headers=admin, json={
        'name': f'Category {slug}', 'slug': f'category-{slug}',
    })
    assert category.status_code == 201, category.text
    product = client.post('/api/v1/seller/products', headers=seller, json={
        'shop_id': shop_id, 'category_id': category.json()['id'],
        'name': f'Product {slug}', 'slug': f'product-{slug}',
    })
    assert product.status_code == 201, product.text
    product_id = product.json()['id']
    variant = client.post(f'/api/v1/seller/products/{product_id}/variants', headers=seller, json={
        'sku': f'SKU-{slug}', 'price': '25.00', 'stock': 1,
    })
    assert variant.status_code == 201, variant.text
    submitted = client.post(f'/api/v1/seller/products/{product_id}/submit', headers=seller)
    assert submitted.status_code == 200, submitted.text
    approved = client.post(
        f'/api/v1/admin/products/{product_id}/moderate', headers=admin,
        json={'decision': 'approved'},
    )
    assert approved.status_code == 200, approved.text
    return category.json()['id'], product_id


def test_admin_category_slug_cannot_exceed_database_limit(client, db):
    admin, _, _ = create_seller_shop(client, db, 'category-slug-length')

    response = client.post('/api/v1/admin/categories', headers=admin, json={
        'name': 'Long category slug', 'slug': 'a' * 181,
    })

    assert response.status_code == 422, response.text


def test_seller_cannot_create_product_in_inactive_category(client, db):
    admin, seller, shop_id = create_seller_shop(client, db, 'inactive-create')
    category = client.post('/api/v1/admin/categories', headers=admin, json={
        'name': 'Inactive category', 'slug': 'inactive-create-category',
    })
    assert category.status_code == 201, category.text
    category_id = UUID(category.json()['id'])
    category_row = db.get(Category, category_id)
    category_row.is_active = False
    db.commit()

    response = client.post('/api/v1/seller/products', headers=seller, json={
        'shop_id': shop_id, 'category_id': str(category_id),
        'name': 'Blocked product', 'slug': 'blocked-inactive-product',
    })

    assert response.status_code == 409, response.text
    assert response.json()['detail'] == 'Category is not active'


def test_deactivating_category_hides_approved_product(client, db):
    admin, seller, shop_id = create_seller_shop(client, db, 'inactive-public')
    category_id, product_id = create_approved_category_product(
        client, admin, seller, shop_id, 'inactive-public',
    )

    before = client.get('/api/v1/products')
    assert before.status_code == 200, before.text
    assert [item['id'] for item in before.json()['items']] == [product_id]
    assert client.get(f'/api/v1/products/{product_id}').status_code == 200

    category_row = db.get(Category, UUID(category_id))
    category_row.is_active = False
    db.commit()

    after = client.get('/api/v1/products')
    assert after.status_code == 200, after.text
    assert after.json()['items'] == []
    assert after.json()['total'] == 0
    assert client.get(f'/api/v1/products/{product_id}').status_code == 404

def test_active_category_product_remains_public(client, db):
    admin, seller, shop_id = create_seller_shop(client, db, 'active-public')
    category_id, product_id = create_approved_category_product(
        client, admin, seller, shop_id, 'active-public',
    )

    category_row = db.get(Category, UUID(category_id))
    assert category_row.is_active is True
    listing = client.get('/api/v1/products')
    assert listing.status_code == 200, listing.text
    assert [item['id'] for item in listing.json()['items']] == [product_id]
    detail = client.get(f'/api/v1/products/{product_id}')
    assert detail.status_code == 200, detail.text
    assert detail.json()['id'] == product_id
    assert detail.json()['category_id'] == category_id
