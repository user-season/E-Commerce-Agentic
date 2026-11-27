"""Integration tests for seller reviews listing, replies, and product-scoped customer review eligibility."""

from decimal import Decimal
from uuid import uuid4

from app.modules.catalog.models import Category, Product, ProductVariant
from app.modules.inventory.models import Inventory
from app.modules.orders.models import Order, OrderItem, ShopOrder
from app.modules.sellers.seller_models import Shop, ShopMember
from app.modules.users.user_models import User
from tests.test_marketplace_flow import register_and_login


def _seed_delivered_order(db, seller_id, buyer_id, shop_slug: str, product_name: str):
    shop = Shop(
        owner_id=seller_id,
        name=f"Shop {shop_slug}",
        slug=shop_slug,
        status="active",
    )
    category = Category(name=f"Cat {shop_slug}", slug=f"cat-{shop_slug}", is_active=True)
    db.add_all([shop, category])
    db.flush()

    product = Product(
        shop_id=shop.id,
        category_id=category.id,
        name=product_name,
        slug=f"prod-{shop_slug}-{uuid4().hex[:6]}",
        description="Mô tả sản phẩm",
        status="approved",
    )
    db.add(product)
    db.flush()

    variant = ProductVariant(
        product_id=product.id,
        sku=f"SKU-{shop_slug.upper()}",
        price=Decimal("250000.00"),
        attributes={"size": "M"},
        is_active=True,
    )
    db.add(variant)
    db.flush()

    db.add(Inventory(variant_id=variant.id, quantity_on_hand=10, quantity_reserved=0))

    order = Order(
        order_number=f"ORD-{uuid4().hex[:8].upper()}",
        user_id=buyer_id,
        status="COMPLETED",
        total_amount=Decimal("250000.00"),
        shipping_address_snapshot={},
    )
    db.add(order)
    db.flush()

    shop_order = ShopOrder(
        order_id=order.id,
        shop_id=shop.id,
        status="DELIVERED",
        subtotal_amount=Decimal("250000.00"),
    )
    db.add(shop_order)
    db.flush()

    order_item = OrderItem(
        shop_order_id=shop_order.id,
        product_id=product.id,
        variant_id=variant.id,
        product_name=product.name,
        sku_snapshot=variant.sku,
        attributes_snapshot=variant.attributes,
        unit_price=variant.price,
        quantity=1,
        total_amount=variant.price,
    )
    db.add(order_item)
    db.commit()
    return shop, product, order, order_item


def test_seller_reviews_list_filter_reply_and_public_visibility(client, db):
    seller_id, seller_headers = register_and_login(client, f"seller-{uuid4().hex[:6]}@example.com")
    member_id, member_headers = register_and_login(client, f"member-{uuid4().hex[:6]}@example.com")
    buyer_id, buyer_headers = register_and_login(client, f"buyer-{uuid4().hex[:6]}@example.com")
    outsider_id, outsider_headers = register_and_login(client, f"outsider-{uuid4().hex[:6]}@example.com")

    from uuid import UUID

    shop, product, order, order_item = _seed_delivered_order(
        db, UUID(seller_id), UUID(buyer_id), f"shop-a-{uuid4().hex[:6]}", "Áo khoác gió NAOH"
    )
    other_shop, other_product, _, other_item = _seed_delivered_order(
        db, UUID(outsider_id), UUID(buyer_id), f"shop-b-{uuid4().hex[:6]}", "Quần kaki NAOH"
    )

    db.add(ShopMember(shop_id=shop.id, user_id=UUID(member_id), role="staff", status="active"))
    db.commit()

    # Product-scoped review candidates only return eligible items for the requested product
    scoped_candidates = client.get(
        f"/api/v1/reviews/candidates?product_id={product.id}",
        headers=buyer_headers,
    )
    assert scoped_candidates.status_code == 200, scoped_candidates.text
    assert [item["id"] for item in scoped_candidates.json()["items"]] == [str(order_item.id)]

    # Buyer creates review for shop's product
    created = client.post(
        "/api/v1/reviews",
        headers=buyer_headers,
        json={
            "order_item_id": str(order_item.id),
            "rating": 4,
            "comment": "  Vải đẹp, giao nhanh!  ",
        },
    )
    assert created.status_code == 201, created.text
    review_data = created.json()
    review_id = review_data["id"]
    assert review_data["comment"] == "Vải đẹp, giao nhanh!"
    assert review_data["product_name"] == "Áo khoác gió NAOH"
    assert review_data["order_number"] == order.order_number

    # Product-scoped candidates are now empty for this product, while other product remains eligible
    assert (
        client.get(f"/api/v1/reviews/candidates?product_id={product.id}", headers=buyer_headers).json()["items"]
        == []
    )
    assert (
        len(
            client.get(
                f"/api/v1/reviews/candidates?product_id={other_product.id}",
                headers=buyer_headers,
            ).json()["items"]
        )
        == 1
    )

    # Outsider cannot read seller reviews or reply
    assert client.get(f"/api/v1/seller/shops/{shop.id}/reviews", headers=outsider_headers).status_code == 403
    assert (
        client.post(
            f"/api/v1/seller/shops/{shop.id}/reviews/{review_id}/reply",
            headers=outsider_headers,
            json={"reply": "Unauthorized"},
        ).status_code
        == 403
    )

    # Seller lists reviews with summary stats and filters
    seller_list = client.get(f"/api/v1/seller/shops/{shop.id}/reviews", headers=seller_headers)
    assert seller_list.status_code == 200, seller_list.text
    body = seller_list.json()
    assert body["total_reviews"] == 1
    assert body["unreplied_count"] == 1
    assert body["average_rating"] == 4.0
    assert body["items"][0]["id"] == review_id
    assert body["items"][0]["product_name"] == "Áo khoác gió NAOH"
    assert body["items"][0]["order_number"] == order.order_number
    assert body["items"][0]["seller_reply"] is None

    # Filter unreplied / replied / rating / search
    assert (
        client.get(f"/api/v1/seller/shops/{shop.id}/reviews?replied=false", headers=seller_headers).json()["total"]
        == 1
    )
    assert (
        client.get(f"/api/v1/seller/shops/{shop.id}/reviews?replied=true", headers=seller_headers).json()["total"]
        == 0
    )
    assert (
        client.get(f"/api/v1/seller/shops/{shop.id}/reviews?rating=5", headers=seller_headers).json()["total"] == 0
    )
    assert (
        client.get(f"/api/v1/seller/shops/{shop.id}/reviews?rating=4&search=khoác", headers=seller_headers).json()[
            "total"
        ]
        == 1
    )

    # Blank reply is rejected
    assert (
        client.post(
            f"/api/v1/seller/shops/{shop.id}/reviews/{review_id}/reply",
            headers=seller_headers,
            json={"reply": "   "},
        ).status_code
        == 422
    )

    # Cross-shop review_id returns 404 (other shop owner cannot reply to shop A's review)
    assert (
        client.post(
            f"/api/v1/seller/shops/{other_shop.id}/reviews/{review_id}/reply",
            headers=outsider_headers,
            json={"reply": "Wrong shop"},
        ).status_code
        == 404
    )

    # Seller replies to the review
    replied = client.post(
        f"/api/v1/seller/shops/{shop.id}/reviews/{review_id}/reply",
        headers=seller_headers,
        json={"reply": "  Cảm ơn bạn đã ủng hộ shop!  "},
    )
    assert replied.status_code == 200, replied.text
    replied_body = replied.json()
    assert replied_body["seller_reply"] == "Cảm ơn bạn đã ủng hộ shop!"
    assert replied_body["seller_replied_at"] is not None

    # Active shop member can update the reply
    edited = client.post(
        f"/api/v1/seller/shops/{shop.id}/reviews/{review_id}/reply",
        headers=member_headers,
        json={"reply": "Cảm ơn bạn rất nhiều, hẹn gặp lại!"},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["seller_reply"] == "Cảm ơn bạn rất nhiều, hẹn gặp lại!"

    # Unreplied count is now 0
    after_reply = client.get(f"/api/v1/seller/shops/{shop.id}/reviews", headers=seller_headers).json()
    assert after_reply["unreplied_count"] == 0

    # Seller reply appears on public product review summary & customer /reviews/me
    public_summary = client.get(f"/api/v1/reviews/product/{product.id}/summary").json()
    assert public_summary["items"][0]["seller_reply"] == "Cảm ơn bạn rất nhiều, hẹn gặp lại!"
    assert public_summary["items"][0]["seller_replied_at"] is not None

    my_reviews = client.get(f"/api/v1/reviews/me?product_id={product.id}", headers=buyer_headers).json()
    assert len(my_reviews) == 1
    assert my_reviews[0]["seller_reply"] == "Cảm ơn bạn rất nhiều, hẹn gặp lại!"
    assert my_reviews[0]["product_name"] == "Áo khoác gió NAOH"

    # Other product has no reviews in /reviews/me?product_id=...
    assert client.get(f"/api/v1/reviews/me?product_id={other_product.id}", headers=buyer_headers).json() == []
