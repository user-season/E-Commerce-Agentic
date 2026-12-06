"""Tests for enriched public product detail and review breakdown responses."""

from decimal import Decimal
from uuid import uuid4

from app.modules.catalog.models import Brand, Category, Product, ProductImage, ProductVariant
from app.modules.inventory.models import Inventory
from app.modules.orders.models import Order, OrderItem, ShopOrder
from app.modules.reviews.models import ProductReview
from app.modules.sellers.seller_models import Shop
from app.modules.users.user_models import User


def test_public_product_detail_and_review_summary_include_rich_metadata(client, db):
    owner = User(email=f"owner-{uuid4()}@example.test", password_hash="unused", full_name="Owner", status="active")
    buyer = User(email=f"buyer-{uuid4()}@example.test", password_hash="unused", full_name="Buyer", status="active")
    db.add_all([owner, buyer])
    db.flush()

    shop = Shop(
        owner_id=owner.id,
        name="Tech Corner",
        slug=f"tech-corner-{uuid4().hex[:6]}",
        description="Cửa hàng công nghệ chính hãng",
        logo_url="https://example.com/logo.png",
        status="active",
    )
    parent_cat = Category(name="Điện tử", slug=f"dien-tu-{uuid4().hex[:6]}", is_active=True)
    brand = Brand(name="Sony", slug=f"sony-{uuid4().hex[:6]}")
    db.add_all([shop, parent_cat, brand])
    db.flush()

    child_cat = Category(name="Tai nghe", slug=f"tai-nghe-{uuid4().hex[:6]}", parent_id=parent_cat.id, is_active=True)
    db.add(child_cat)
    db.flush()

    product = Product(
        shop_id=shop.id,
        category_id=child_cat.id,
        brand_id=brand.id,
        name="Tai nghe Sony WH-CH720N",
        slug=f"sony-wh-ch720n-{uuid4().hex[:6]}",
        description="Tai nghe chống ồn chủ động nhẹ nhàng cho công việc hằng ngày.",
        status="approved",
    )
    db.add(product)
    db.flush()

    v1 = ProductVariant(
        product_id=product.id,
        sku="SONY-BLK",
        price=Decimal("2490000.00"),
        attributes={"mau_sac": "Đen", "ket_noi": "Bluetooth"},
        is_active=True,
    )
    v2 = ProductVariant(
        product_id=product.id,
        sku="SONY-WHT",
        price=Decimal("2590000.00"),
        attributes={"mau_sac": "Trắng", "ket_noi": "Bluetooth"},
        is_active=True,
    )
    db.add_all([v1, v2])
    db.flush()

    db.add_all([
        Inventory(variant_id=v1.id, quantity_on_hand=15, quantity_reserved=2),
        Inventory(variant_id=v2.id, quantity_on_hand=8, quantity_reserved=0),
        ProductImage(product_id=product.id, variant_id=v1.id, url="https://example.com/black.jpg", sort_order=0),
    ])

    order = Order(
        order_number=f"ORD-{uuid4().hex[:8]}",
        user_id=buyer.id,
        status="COMPLETED",
        total_amount=Decimal("2490000.00"),
        shipping_address_snapshot={},
    )
    db.add(order)
    db.flush()
    part = ShopOrder(order_id=order.id, shop_id=shop.id, status="DELIVERED", subtotal_amount=Decimal("2490000.00"))
    db.add(part)
    db.flush()
    order_item = OrderItem(
        shop_order_id=part.id,
        product_id=product.id,
        variant_id=v1.id,
        product_name=product.name,
        sku_snapshot=v1.sku,
        attributes_snapshot=v1.attributes,
        unit_price=v1.price,
        quantity=3,
        total_amount=v1.price * 3,
    )
    db.add(order_item)
    db.flush()
    db.add(ProductReview(
        user_id=buyer.id,
        product_id=product.id,
        order_item_id=order_item.id,
        rating=5,
        comment="Âm thanh rõ và đeo rất êm.",
        status="visible",
    ))
    db.commit()

    detail = client.get(f"/api/v1/products/{product.id}")
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert body["brand_id"] == str(brand.id)
    assert body["brand_name"] == "Sony"
    assert body["category_name"] == "Tai nghe"
    assert body["category_path"] == ["Điện tử", "Tai nghe"]
    assert Decimal(str(body["min_price"])) == Decimal("2490000.00")
    assert Decimal(str(body["max_price"])) == Decimal("2590000.00")
    assert body["total_stock"] == 21
    assert body["sold_count"] == 3
    assert body["shop"]["name"] == "Tech Corner"
    assert body["shop"]["description"] == "Cửa hàng công nghệ chính hãng"
    assert body["shop"]["product_count"] == 1
    assert body["shop"]["review_count"] == 1
    assert body["shop"]["average_rating"] == 5.0

    reviews = client.get(f"/api/v1/reviews/product/{product.id}/summary")
    assert reviews.status_code == 200, reviews.text
    review_body = reviews.json()
    assert review_body["rating_breakdown"] == {"5": 1, "4": 0, "3": 0, "2": 0, "1": 0}
    assert set(review_body["items"][0]) == {
        "id",
        "rating",
        "comment",
        "created_at",
        "seller_reply",
        "seller_replied_at",
    }
