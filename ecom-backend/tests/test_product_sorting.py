from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from app.modules.catalog.models import Brand, Category, Product, ProductVariant
from app.modules.inventory.models import Inventory
from app.modules.orders.models import Order, OrderItem, ShopOrder
from app.modules.reviews.models import ProductReview
from app.modules.sellers.seller_models import Shop
from app.modules.users.user_models import User


@pytest.fixture
def product_catalog(db):
    seller = User(
        id=uuid4(),
        email="sort-seller@example.com",
        password_hash="test-hash",
        full_name="Sort Seller",
    )
    shop = Shop(
        id=uuid4(),
        owner_id=seller.id,
        name="Sort Shop",
        slug="sort-shop",
        status="active",
        is_on_vacation=False,
    )
    category = Category(id=uuid4(), name="Sort Category", slug="sort-category")
    db.add_all([seller, shop, category])

    products = [
        Product(
            id=UUID("00000000-0000-0000-0000-000000000001"),
            shop_id=shop.id,
            category_id=category.id,
            name="Old Product",
            slug="old-product",
            status="approved",
            created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            updated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        ),
        Product(
            id=UUID("00000000-0000-0000-0000-000000000002"),
            shop_id=shop.id,
            category_id=category.id,
            name="Tie Product A",
            slug="tie-product-a",
            status="approved",
            created_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
            updated_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
        ),
        Product(
            id=UUID("00000000-0000-0000-0000-000000000003"),
            shop_id=shop.id,
            category_id=category.id,
            name="Tie Product B",
            slug="tie-product-b",
            status="approved",
            created_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
            updated_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
        ),
    ]
    variants = [
        ProductVariant(product_id=products[0].id, sku="OLD-A", price=Decimal("30.00"), is_active=True),
        ProductVariant(product_id=products[0].id, sku="OLD-INACTIVE", price=Decimal("1.00"), is_active=False),
        ProductVariant(product_id=products[1].id, sku="TIE-A", price=Decimal("20.00"), is_active=True),
        ProductVariant(product_id=products[1].id, sku="TIE-A-CHEAP", price=Decimal("10.00"), is_active=True),
        ProductVariant(product_id=products[2].id, sku="TIE-B", price=Decimal("20.00"), is_active=True),
    ]
    db.add_all([*products, *variants])
    db.commit()
    return products, shop, seller


@pytest.fixture
def sales_and_reviews(db, product_catalog):
    products, shop, seller = product_catalog
    variants = db.query(ProductVariant).all()
    variants_by_sku = {variant.sku: variant for variant in variants}
    orders = [
        Order(user_id=seller.id, order_number=f"TEST-{index}", status="COMPLETED", total_amount=Decimal("10.00"), shipping_address_snapshot={})
        for index in range(3)
    ]
    db.add_all(orders)
    db.flush()
    delivered = [ShopOrder(order_id=order.id, shop_id=shop.id, status="DELIVERED", subtotal_amount=Decimal("10.00")) for order in orders[:2]]
    cancelled = ShopOrder(order_id=orders[2].id, shop_id=shop.id, status="CANCELLED", subtotal_amount=Decimal("10.00"))
    db.add_all([*delivered, cancelled])
    db.flush()
    items = [
        OrderItem(shop_order_id=delivered[0].id, product_id=products[0].id, variant_id=variants_by_sku["OLD-A"].id, product_name=products[0].name, sku_snapshot="OLD-A", attributes_snapshot={}, unit_price=Decimal("30.00"), quantity=3, total_amount=Decimal("90.00")),
        OrderItem(shop_order_id=delivered[1].id, product_id=products[0].id, variant_id=variants_by_sku["OLD-A"].id, product_name=products[0].name, sku_snapshot="OLD-A", attributes_snapshot={}, unit_price=Decimal("30.00"), quantity=2, total_amount=Decimal("60.00")),
        OrderItem(shop_order_id=delivered[0].id, product_id=products[2].id, variant_id=variants_by_sku["TIE-B"].id, product_name=products[2].name, sku_snapshot="TIE-B", attributes_snapshot={}, unit_price=Decimal("20.00"), quantity=1, total_amount=Decimal("20.00")),
        OrderItem(shop_order_id=cancelled.id, product_id=products[0].id, variant_id=variants_by_sku["OLD-A"].id, product_name=products[0].name, sku_snapshot="OLD-A", attributes_snapshot={}, unit_price=Decimal("30.00"), quantity=99, total_amount=Decimal("2970.00")),
    ]
    db.add_all(items)
    db.flush()
    db.add_all([
        ProductReview(user_id=seller.id, product_id=products[0].id, order_item_id=items[0].id, rating=5, status="visible"),
        ProductReview(user_id=seller.id, product_id=products[0].id, order_item_id=items[1].id, rating=3, status="visible"),
        ProductReview(user_id=seller.id, product_id=products[0].id, order_item_id=items[3].id, rating=1, status="hidden"),
        ProductReview(user_id=seller.id, product_id=products[2].id, order_item_id=items[2].id, rating=5, status="visible"),
    ])
    db.commit()
    return products


def product_slugs(response):
    return [product["slug"] for product in response.json()["items"]]


@pytest.mark.parametrize("params", [{}, {"sort": "newest"}])
def test_products_default_to_newest_with_id_tie_breaker(client, product_catalog, params):
    response = client.get("/api/v1/products", params=params)

    assert response.status_code == 200, response.text
    assert product_slugs(response) == ["tie-product-b", "tie-product-a", "old-product"]


@pytest.mark.parametrize(
    ("sort_option", "expected_slugs"),
    [
        ("price_asc", ["tie-product-a", "tie-product-b", "old-product"]),
        ("price_desc", ["old-product", "tie-product-b", "tie-product-a"]),
    ],
)
def test_products_sort_by_minimum_active_variant_price(
    client, product_catalog, sort_option, expected_slugs
):
    response = client.get("/api/v1/products", params={"sort": sort_option})

    assert response.status_code == 200, response.text
    assert product_slugs(response) == expected_slugs


def test_price_sort_uses_only_active_variants_for_minimum_price(client, product_catalog):
    response = client.get("/api/v1/products", params={"sort": "price_asc"})

    assert response.status_code == 200, response.text
    products = {product["slug"]: product for product in response.json()["items"]}
    assert products["tie-product-a"]["min_price"] == "10.00"
    assert products["old-product"]["min_price"] == "30.00"


def test_products_filter_by_inclusive_price_range(client, product_catalog):
    response = client.get("/api/v1/products", params={"min_price": 10, "max_price": 20})

    assert response.status_code == 200, response.text
    assert product_slugs(response) == ["tie-product-b", "tie-product-a"]
    assert response.json()["total"] == 2


def test_products_filter_by_lower_or_upper_price_only(client, product_catalog):
    lower_response = client.get("/api/v1/products", params={"min_price": 20})
    upper_response = client.get("/api/v1/products", params={"max_price": 20})

    assert lower_response.status_code == 200, lower_response.text
    assert product_slugs(lower_response) == ["tie-product-b", "old-product"]
    assert upper_response.status_code == 200, upper_response.text
    assert product_slugs(upper_response) == ["tie-product-b", "tie-product-a"]


def test_products_paginate_after_price_filtering(client, product_catalog):
    response = client.get("/api/v1/products", params={"min_price": 10, "max_price": 30, "page_size": 1, "page": 2})

    assert response.status_code == 200, response.text
    assert product_slugs(response) == ["tie-product-a"]
    assert response.json()["total"] == 3
    assert response.json()["total_pages"] == 3


def test_products_reject_invalid_price_range(client, product_catalog):
    response = client.get("/api/v1/products", params={"min_price": 30, "max_price": 10})

    assert response.status_code == 422


def test_products_include_public_rating_and_sold_aggregates(client, sales_and_reviews):
    response = client.get("/api/v1/products")

    assert response.status_code == 200, response.text
    products = {product["slug"]: product for product in response.json()["items"]}
    assert products["old-product"]["average_rating"] == 4
    assert products["old-product"]["review_count"] == 2
    assert products["old-product"]["sold_count"] == 5
    assert products["tie-product-a"]["sold_count"] == 0


def test_products_filter_by_average_visible_rating(client, sales_and_reviews):
    response = client.get("/api/v1/products", params={"min_rating": 4})

    assert response.status_code == 200, response.text
    assert product_slugs(response) == ["tie-product-b", "old-product"]
    products = {product["slug"]: product for product in response.json()["items"]}
    assert products["tie-product-b"]["average_rating"] == 5.0
    assert products["tie-product-b"]["review_count"] == 1
    assert products["old-product"]["average_rating"] == 4.0
    assert products["old-product"]["review_count"] == 2


def test_products_filter_by_delivered_sold_quantity_only(client, sales_and_reviews):
    response = client.get("/api/v1/products", params={"min_sold": 5})

    assert response.status_code == 200, response.text
    assert product_slugs(response) == ["old-product"]
    product = response.json()["items"][0]
    assert product["sold_count"] == 5


def test_products_combine_rating_and_sold_filters_before_pagination(client, sales_and_reviews):
    response = client.get("/api/v1/products", params={"min_rating": 3, "min_sold": 1, "page_size": 1})

    assert response.status_code == 200, response.text
    assert product_slugs(response) == ["tie-product-b"]
    assert response.json()["total"] == 2


def test_products_reject_invalid_rating_and_sold_filters(client, product_catalog):
    bad_rating = client.get("/api/v1/products", params={"min_rating": 5.1})
    bad_sold = client.get("/api/v1/products", params={"min_sold": -1})

    assert bad_rating.status_code == 422
    assert bad_sold.status_code == 422


def test_products_reject_unsupported_sort_value(client, product_catalog):
    response = client.get("/api/v1/products", params={"sort": "rating"})

    assert response.status_code == 422


def test_product_search_applies_brand_attributes_price_and_stock_to_same_variant(client, db, product_catalog):
    products, shop, _ = product_catalog
    brand = Brand(id=uuid4(), name="Acme", slug="acme")
    products[0].brand_id = brand.id
    qualifying = ProductVariant(
        product_id=products[0].id, sku="MATCHING-BLUE-M", price=Decimal("30.00"),
        attributes={"color": "blue", "size": "M"}, is_active=True,
    )
    wrong_color = ProductVariant(
        product_id=products[0].id, sku="WRONG-COLOR", price=Decimal("20.00"),
        attributes={"color": "red", "size": "M"}, is_active=True,
    )
    wrong_brand_product = Product(
        id=uuid4(), shop_id=shop.id, category_id=products[0].category_id,
        name="Different Brand", slug="different-brand", status="approved",
    )
    wrong_brand_variant = ProductVariant(
        product_id=wrong_brand_product.id, sku="OTHER-MATCH", price=Decimal("30.00"),
        attributes={"color": "blue", "size": "M"}, is_active=True,
    )
    db.add_all([brand, qualifying, wrong_color, wrong_brand_product, wrong_brand_variant])
    db.flush()
    db.add(Inventory(variant_id=qualifying.id, quantity_on_hand=5, quantity_reserved=3))
    db.add(Inventory(variant_id=wrong_color.id, quantity_on_hand=5, quantity_reserved=0))
    db.add(Inventory(variant_id=wrong_brand_variant.id, quantity_on_hand=5, quantity_reserved=0))
    db.commit()

    response = client.get("/api/v1/products", params={
        "brand": "Acme", "attributes": '{"color":"blue","size":"M"}',
        "min_price": 25, "max_price": 35, "in_stock": "true",
    })

    assert response.status_code == 200, response.text
    assert [item["slug"] for item in response.json()["items"]] == ["old-product"]
    assert response.json()["items"][0]["selected_variant"]["sku"] == "MATCHING-BLUE-M"
    assert response.json()["items"][0]["selected_variant"]["available_quantity"] == 2


def test_product_search_rejects_malformed_variant_attributes(client, product_catalog):
    response = client.get("/api/v1/products", params={"attributes": "not-json"})

    assert response.status_code == 422


def test_public_product_detail_returns_visible_rating_and_sales_aggregates(client, sales_and_reviews):
    product_id = sales_and_reviews[0].id

    response = client.get(f"/api/v1/products/{product_id}")

    assert response.status_code == 200, response.text
    assert response.json()["average_rating"] == 4
    assert response.json()["review_count"] == 2
    assert response.json()["sold_count"] == 5


def test_public_product_detail_returns_zero_rating_without_visible_reviews(client, product_catalog):
    product_id = product_catalog[0][1].id

    response = client.get(f"/api/v1/products/{product_id}")

    assert response.status_code == 200, response.text
    assert response.json()["average_rating"] == 0
    assert response.json()["review_count"] == 0


def test_public_product_search_can_be_scoped_to_shop(client, product_catalog):
    products, shop, _ = product_catalog

    response = client.get("/api/v1/products", params={"shop_id": str(shop.id)})

    assert response.status_code == 200, response.text
    assert len(response.json()["items"]) == len(products)
    assert all(item["shop_id"] == str(shop.id) for item in response.json()["items"])


def test_public_review_summary_is_paginated_and_hides_reviewer_identity(client, sales_and_reviews):
    product_id = sales_and_reviews[0].id

    response = client.get(
        f"/api/v1/reviews/product/{product_id}/summary",
        params={"page": 1, "page_size": 1},
    )

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["average_rating"] == 4
    assert data["review_count"] == 2
    assert data["total"] == 2 and data["total_pages"] == 2
    assert len(data["items"]) == 1
    assert set(data["items"][0]) == {
        "id",
        "rating",
        "comment",
        "created_at",
        "seller_reply",
        "seller_replied_at",
    }


def test_public_review_summary_hides_reviews_for_non_public_product(
    client, db, sales_and_reviews, product_catalog,
):
    product = sales_and_reviews[0]
    _, shop, _ = product_catalog
    shop.is_on_vacation = True
    db.commit()

    response = client.get(f"/api/v1/reviews/product/{product.id}/summary")

    assert response.status_code == 404


def test_public_review_summary_returns_no_reviews_as_zero(client, product_catalog):
    product_id = product_catalog[0][0].id

    response = client.get(f"/api/v1/reviews/product/{product_id}/summary")

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["average_rating"] == 0
    assert data["review_count"] == 0 and data["items"] == []
