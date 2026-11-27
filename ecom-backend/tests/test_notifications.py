"""Integration tests for persistent user notifications and real event triggers."""

from uuid import UUID, uuid4

from app.modules.access.models import Role, UserRole
from app.modules.notifications.models import UserNotification
from tests.checkout_helpers import checkout_request
from tests.test_marketplace_flow import register_and_login


def test_notifications_lifecycle_triggers_and_isolation(client, db):
    admin_id, admin = register_and_login(client, f"notif-admin-{uuid4().hex[:6]}@example.com")
    seller_id, seller = register_and_login(client, f"notif-seller-{uuid4().hex[:6]}@example.com")
    buyer_id, buyer = register_and_login(client, f"notif-buyer-{uuid4().hex[:6]}@example.com")
    outsider_id, outsider = register_and_login(client, f"notif-outsider-{uuid4().hex[:6]}@example.com")

    role = Role(code="ADMIN", name="Admin")
    db.add(role)
    db.flush()
    db.add(UserRole(user_id=UUID(admin_id), role_id=role.id))
    db.commit()

    # 1. Seller application approved triggers a persistent seller notification
    application = client.post(
        "/api/v1/seller-applications",
        headers=seller,
        json={"shop_name": "Notif Shop", "slug": f"notif-shop-{uuid4().hex[:6]}", "business_type": "individual"},
    )
    assert application.status_code == 201, application.text
    shop = client.post(
        f"/api/v1/admin/seller-applications/{application.json()['id']}/approve",
        headers=admin,
    )
    assert shop.status_code == 200, shop.text
    shop_id = shop.json()["id"]

    seller_notifs = client.get("/api/v1/notifications", headers=seller)
    assert seller_notifs.status_code == 200, seller_notifs.text
    assert seller_notifs.json()["unread_count"] == 1
    assert seller_notifs.json()["items"][0]["category"] == "seller"
    assert seller_notifs.json()["items"][0]["link_url"] == "/seller/shop"

    # 2. Setup product, checkout, advance order, deliver, review, and seller reply
    category = client.post(
        "/api/v1/admin/categories",
        headers=admin,
        json={"name": "Notif Cat", "slug": f"notif-cat-{uuid4().hex[:6]}"},
    ).json()
    product = client.post(
        "/api/v1/seller/products",
        headers=seller,
        json={"shop_id": shop_id, "category_id": category["id"], "name": "Áo sơ mi", "slug": f"ao-{uuid4().hex[:6]}"},
    ).json()
    variant = client.post(
        f"/api/v1/seller/products/{product['id']}/variants",
        headers=seller,
        json={"sku": f"SKU-{uuid4().hex[:6]}", "price": "199000.00", "stock": 5},
    ).json()
    client.post(f"/api/v1/seller/products/{product['id']}/submit", headers=seller)
    client.post(f"/api/v1/admin/products/{product['id']}/moderate", headers=admin, json={"decision": "approved"})

    address = client.post(
        "/api/v1/users/me/addresses",
        headers=buyer,
        json={
            "recipient_name": "Buyer",
            "recipient_phone": "0901234567",
            "province": "HCM",
            "district": "1",
            "ward": "Ben Nghe",
            "address_line": "10 Le Loi",
            "is_default": True,
        },
    ).json()
    client.post("/api/v1/cart/items", headers=buyer, json={"variant_id": variant["id"], "quantity": 1})
    order = checkout_request(client, headers=buyer, json={"address_id": address["id"], "payment_method": "COD"}).json()
    order_detail = client.get(f"/api/v1/orders/{order['id']}", headers=buyer).json()
    part_id = order_detail["shop_orders"][0]["order"]["id"]
    order_item_id = order_detail["shop_orders"][0]["items"][0]["id"]

    # Seller advances order through SHIPPED, buyer confirms DELIVERED
    for _ in range(3):
        assert client.post(f"/api/v1/seller/shop-orders/{part_id}/advance", headers=seller).status_code == 200
    assert client.post(f"/api/v1/orders/shop-orders/{part_id}/received", headers=buyer).status_code == 200

    # Seller sends a message to buyer
    convo = client.post(f"/api/v1/shops/{shop_id}/messages/conversations", headers=buyer).json()
    assert (
        client.post(
            f"/api/v1/messages/conversations/{convo['id']}/messages",
            headers=seller,
            json={"body": "Cảm ơn bạn đã đặt hàng!"},
        ).status_code
        == 201
    )

    # Buyer writes review and seller replies
    review = client.post(
        "/api/v1/reviews",
        headers=buyer,
        json={"order_item_id": order_item_id, "rating": 5, "comment": "Rất vừa vặn"},
    )
    assert review.status_code == 201, review.text
    assert (
        client.post(
            f"/api/v1/seller/shops/{shop_id}/reviews/{review.json()['id']}/reply",
            headers=seller,
            json={"reply": "Shop cảm ơn bạn nhiều!"},
        ).status_code
        == 200
    )

    # Buyer has durable notifications across order, message, and review categories
    buyer_list = client.get("/api/v1/notifications?page=1&page_size=20", headers=buyer)
    assert buyer_list.status_code == 200, buyer_list.text
    page = buyer_list.json()
    # 1 checkout + 3 seller advances + 1 delivered + 1 seller message + 1 review reply = 7
    assert page["total"] == 7
    assert page["unread_count"] == 7
    categories = {item["category"] for item in page["items"]}
    assert categories == {"order", "message", "review"}

    # Category filter works
    review_only = client.get("/api/v1/notifications?category=review", headers=buyer).json()
    assert review_only["total"] == 1
    assert review_only["items"][0]["link_url"] == f"/products/{product['id']}?tab=reviews"

    # Toggle single notification read -> unread -> read persists in DB
    target_id = page["items"][0]["id"]
    marked_read = client.patch(
        f"/api/v1/notifications/{target_id}",
        headers=buyer,
        json={"is_read": True},
    )
    assert marked_read.status_code == 200, marked_read.text
    assert marked_read.json()["is_read"] is True
    assert marked_read.json()["read_at"] is not None

    assert client.get("/api/v1/notifications?unread_only=true", headers=buyer).json()["total"] == 6

    marked_unread = client.patch(
        f"/api/v1/notifications/{target_id}",
        headers=buyer,
        json={"is_read": False},
    )
    assert marked_unread.status_code == 200
    assert marked_unread.json()["is_read"] is False
    assert marked_unread.json()["read_at"] is None
    assert client.get("/api/v1/notifications?unread_only=true", headers=buyer).json()["total"] == 7

    # Cross-user isolation: outsider sees 0 notifications and cannot mutate or delete buyer's notification
    assert client.get("/api/v1/notifications", headers=outsider).json()["total"] == 0
    assert (
        client.patch(
            f"/api/v1/notifications/{target_id}",
            headers=outsider,
            json={"is_read": True},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/notifications/{target_id}", headers=outsider).status_code == 404

    # Mark all read updates every unread notification of buyer only
    mark_all = client.post("/api/v1/notifications/read-all", headers=buyer)
    assert mark_all.status_code == 200, mark_all.text
    assert mark_all.json() == {"updated_count": 7, "unread_count": 0}
    assert client.get("/api/v1/notifications?unread_only=true", headers=buyer).json()["total"] == 0
    # Seller's unread notification remains untouched
    assert client.get("/api/v1/notifications", headers=seller).json()["unread_count"] == 1

    # Delete a notification removes it permanently
    deleted = client.delete(f"/api/v1/notifications/{target_id}", headers=buyer)
    assert deleted.status_code == 204
    assert db.get(UserNotification, UUID(target_id)) is None
    assert client.get("/api/v1/notifications", headers=buyer).json()["total"] == 6
