"""Public shop search is paginated, active-only, and independent of products."""
from datetime import datetime, timezone
from uuid import UUID

import pytest

from app.modules.sellers.seller_models import Shop
from tests.test_marketplace_flow import register_and_login


@pytest.fixture
def shops(client, db):
    owner_id, _ = register_and_login(client, 'shop-search-owner@example.com')
    names = ['NAOH Tech', 'naoh Fashion', 'The Naoh Store', 'Unrelated', '100% Deals', 'Under_score', 'Slash/Shop', 'Cửa hàng Việt']
    rows = [Shop(owner_id=UUID(owner_id), name=name, slug=f'search-shop-{index}',
                 description=f'Description {index}', created_at=datetime(2026, 1, 1, tzinfo=timezone.utc))
            for index, name in enumerate(names)]
    rows.append(Shop(owner_id=UUID(owner_id), name='NAOH Suspended', slug='suspended', status='suspended'))
    db.add_all(rows)
    db.commit()
    return rows


def test_shop_search_preview_and_paginated_results(client, shops):
    response = client.get('/api/v1/shops/search', params={'search': '  nAoH  ', 'page_size': 2})
    assert response.status_code == 200, response.text
    data = response.json()
    assert (data['total'], data['total_pages'], data['page'], data['page_size']) == (3, 2, 1, 2)
    assert len(data['items']) == 2
    second = client.get('/api/v1/shops/search', params={'search': 'naoh', 'page_size': 2, 'page': 2}).json()
    combined = data['items'] + second['items']
    assert len({shop['id'] for shop in combined}) == 3
    assert {shop['name'] for shop in combined} == {'NAOH Tech', 'naoh Fashion', 'The Naoh Store'}
    for shop in combined:
        assert client.get(f"/api/v1/shops/{shop['id']}").status_code == 200
    assert client.get('/api/v1/shops/search', params={'search': 'naoh', 'page': 99}).json()['items'] == []


@pytest.mark.parametrize(('term', 'name'), [('%', '100% Deals'), ('_', 'Under_score'), ('/', 'Slash/Shop'), ('hàng Việt', 'Cửa hàng Việt')])
def test_shop_search_treats_wildcards_literally_and_supports_unicode(client, shops, term, name):
    result = client.get('/api/v1/shops/search', params={'search': term}).json()
    assert result['total'] == 1
    assert result['items'][0]['name'] == name


def test_shop_search_empty_no_match_and_legacy_array_contract(client, shops):
    result = client.get('/api/v1/shops/search', params={'search': 'missing'}).json()
    assert result['items'] == [] and result['total'] == 0 and result['total_pages'] == 0
    all_shops = client.get('/api/v1/shops/search', params={'search': '  '}).json()
    assert all_shops['total'] == 8
    legacy = client.get('/api/v1/shops').json()
    assert isinstance(legacy, list) and len(legacy) == 8
    assert all(shop['status'] == 'active' for shop in legacy)
    filtered = client.get('/api/v1/shops', params={'search': 'naoh', 'limit': 2}).json()
    assert len(filtered) == 2
    assert all('naoh' in shop['name'].lower() for shop in filtered)


@pytest.mark.parametrize('params', [{'page': 0}, {'page': -1}, {'page_size': 0}, {'page_size': 101}, {'search': 'a' * 201}])
def test_shop_search_validates_query(client, params):
    response = client.get('/api/v1/shops/search', params=params)
    assert response.status_code == 422, response.text


def test_shop_search_finds_results_beyond_legacy_first_page(client, db, shops):
    owner_id = shops[0].owner_id
    db.add_all([Shop(owner_id=owner_id, name=f'Other shop {index}', slug=f'other-{index}') for index in range(35)])
    db.commit()
    assert not any(shop['name'] == 'NAOH Tech' for shop in client.get('/api/v1/shops').json())
    result = client.get('/api/v1/shops/search', params={'search': 'NAOH Tech', 'page_size': 2}).json()
    assert result['total'] == 1
    assert result['items'][0]['name'] == 'NAOH Tech'


def test_shop_search_filters_by_public_product_brand_and_keeps_shops_unique(client, db, shops):
    from app.modules.catalog.models import Brand, Category, Product, ProductVariant

    category = Category(name="Shop search category", slug="shop-search-category")
    brand = Brand(name="Samsung", slug="samsung")
    db.add_all([category, brand])
    db.flush()
    product = Product(
        shop_id=shops[0].id, category_id=category.id, brand_id=brand.id,
        name="Samsung phone", slug="samsung-phone", status="approved",
    )
    db.add(product)
    db.flush()
    db.add_all([
        ProductVariant(product_id=product.id, sku="SAMSUNG-1", price=100, is_active=True),
        ProductVariant(product_id=product.id, sku="SAMSUNG-2", price=200, is_active=True),
    ])
    db.commit()

    response = client.get("/api/v1/shops/search", params={"brand": "Samsung"})

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["total"] == 1
    assert [shop["id"] for shop in data["items"]] == [str(shops[0].id)]


def test_shop_search_without_product_filters_preserves_name_only_results(client, shops):
    response = client.get("/api/v1/shops/search", params={"search": "NAOH"})

    assert response.status_code == 200, response.text
    assert response.json()["total"] == 3
    assert {item["name"] for item in response.json()["items"]} == {
        "NAOH Tech", "naoh Fashion", "The Naoh Store",
    }


def test_shop_search_filters_by_variant_attributes(client, db, shops):
    from app.modules.catalog.models import Category, Product, ProductVariant

    category = Category(name="Shop attribute category", slug="shop-attribute-category")
    db.add(category)
    db.flush()
    product = Product(
        shop_id=shops[0].id, category_id=category.id,
        name="Black phone", slug="black-phone", status="approved",
    )
    db.add(product)
    db.flush()
    db.add(ProductVariant(
        product_id=product.id, sku="BLACK-PHONE", price=100,
        attributes={"color": "black"}, is_active=True,
    ))
    db.commit()

    response = client.get("/api/v1/shops/search", params={"attributes": '{"color":"black"}'})

    assert response.status_code == 200, response.text
    assert [item["id"] for item in response.json()["items"]] == [str(shops[0].id)]


@pytest.mark.parametrize("attributes", ["not-json", "[]", '{"color":1}', '{" ":"black"}'])
def test_shop_search_rejects_invalid_variant_attributes(client, attributes):
    response = client.get("/api/v1/shops/search", params={"attributes": attributes})

    assert response.status_code == 422
