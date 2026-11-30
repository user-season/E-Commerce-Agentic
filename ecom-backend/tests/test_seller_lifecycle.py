"""Draft -> reload -> SKU/images -> moderation -> reload persistence contract."""
from tests.test_marketplace_flow import create_seller_shop


def test_seller_lifecycle_persists_children_rejection_and_resubmission(client, db):
    admin, seller, shop_id = create_seller_shop(client, db, 'seller-lifecycle')
    category = client.post('/api/v1/admin/categories', headers=admin, json={'name': 'Lifecycle category', 'slug': 'lifecycle-category'}).json()
    created = client.post('/api/v1/seller/products', headers=seller, json={
        'shop_id': shop_id, 'category_id': category['id'], 'name': 'Saved draft', 'slug': 'saved-draft',
    })
    assert created.status_code == 201, created.text
    product_id = created.json()['id']
    url = f'/api/v1/seller/products/{product_id}'
    assert client.get(url, headers=seller).json()['name'] == 'Saved draft'
    listed = client.get(f'/api/v1/seller/shops/{shop_id}/products', headers=seller).json()
    assert listed[0]['id'] == product_id and listed[0]['status'] == 'draft'
    assert client.post(f'{url}/submit', headers=seller).status_code == 409
    assert client.patch(url, headers=seller, json={'name': 'Updated draft', 'description': 'Persisted description'}).status_code == 200
    for sku, price, stock in [('SKU-M', '25.00', 3), ('SKU-L', '50.50', 2)]:
        result = client.post(f'{url}/variants', headers=seller, json={'sku': sku, 'price': price, 'stock': stock, 'attributes': {'size': sku[-1]}})
        assert result.status_code == 201, result.text
    image = client.post(f'{url}/images', headers=seller, json={'url': 'https://example.com/real-product.jpg', 'sort_order': 0, 'variant_id': None})
    assert image.status_code == 201, image.text
    reloaded = client.get(url, headers=seller).json()
    assert reloaded['description'] == 'Persisted description'
    assert reloaded['name'] == 'Updated draft'
    assert {v['sku']: v['quantity_on_hand'] for v in reloaded['variants']} == {'SKU-M': 3, 'SKU-L': 2}
    assert reloaded['images'][0]['id'] == image.json()['id']
    assert client.post(f'{url}/submit', headers=seller).status_code == 200
    pending = client.get('/api/v1/admin/products/pending', headers=admin).json()
    assert any(row['id'] == product_id for row in pending)
    assert client.patch(url, headers=seller, json={'name': 'Cannot change pending'}).status_code == 409
    result = client.post(f'/api/v1/admin/products/{product_id}/moderate', headers=admin, json={'decision': 'rejected', 'reason': 'Improve description'})
    assert result.status_code == 200, result.text
    assert client.get(url, headers=seller).json()['rejection_reason'] == 'Improve description'
    assert client.patch(url, headers=seller, json={'description': 'Corrected description'}).status_code == 200
    assert client.post(f'{url}/submit', headers=seller).status_code == 200
    assert client.post(f'/api/v1/admin/products/{product_id}/moderate', headers=admin, json={'decision': 'approved'}).status_code == 200
    reloaded = client.get(url, headers=seller).json()
    assert reloaded['status'] == 'approved' and reloaded['rejection_reason'] is None
    assert client.get(f'/api/v1/products/{product_id}').status_code == 200
    remod = client.patch(url, headers=seller, json={'name': 'Edited approved product'})
    assert remod.status_code == 200
    assert remod.json()['status'] == 'pending'
    assert client.get(f'/api/v1/products/{product_id}').status_code == 404
    assert client.patch(url, headers=seller, json={'name': 'Locked while pending'}).status_code == 409
    assert client.post(f'{url}/variants', headers=seller, json={'sku': 'NEW', 'price': '1', 'stock': 1}).status_code == 409
    assert client.post(f'{url}/images', headers=seller, json={'url': 'https://example.com/new.jpg'}).status_code == 409
