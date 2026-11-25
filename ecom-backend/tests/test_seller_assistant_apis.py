"""Tests for Seller Assistant backend APIs: ShopMember access, filters, low-stock, and analytics."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

from app.core.security import create_access_token, hash_password
from app.modules.catalog.models import Category, Product, ProductVariant
from app.modules.inventory.models import Inventory
from app.modules.orders.models import Order, OrderItem, ShopOrder
from app.modules.reviews.models import ProductReview
from app.modules.sellers.seller_models import Shop, ShopMember
from app.modules.users.user_models import User


def _headers(user_id):
    return {"Authorization": f"Bearer {create_access_token(user_id)}"}


def _create_user(db, email: str, full_name: str) -> User:
    user = User(email=email, full_name=full_name, password_hash=hash_password("Secret123!"))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _seed_seller_environment(db):
    owner = _create_user(db, "owner@example.com", "Shop Owner")
    staff = _create_user(db, "staff@example.com", "Active Staff")
    inactive_staff = _create_user(db, "inactive@example.com", "Inactive Staff")
    outsider = _create_user(db, "outsider@example.com", "Outsider")
    buyer = _create_user(db, "buyer@example.com", "Buyer")

    shop = Shop(owner_id=owner.id, name="NAOH Studio", slug="naoh-studio", status="active")
    db.add(shop)
    db.flush()

    db.add(ShopMember(shop_id=shop.id, user_id=staff.id, role="STAFF", status="active"))
    db.add(ShopMember(shop_id=shop.id, user_id=inactive_staff.id, role="STAFF", status="inactive"))

    category = Category(name="Audio", slug="audio")
    db.add(category)
    db.flush()

    p_approved = Product(
        shop_id=shop.id, category_id=category.id, name="Tai nghe Pro", slug="tai-nghe-pro", status="approved",
    )
    p_rejected = Product(
        shop_id=shop.id, category_id=category.id, name="Loa Mini Reject", slug="loa-mini-reject", status="rejected",
    )
    p_draft = Product(
        shop_id=shop.id, category_id=category.id, name="Cáp sạc Draft", slug="cap-sac-draft", status="draft",
    )
    db.add_all([p_approved, p_rejected, p_draft])
    db.flush()

    v_low = ProductVariant(
        product_id=p_approved.id, sku="TN-LOW", price=Decimal("500000.00"),
        attributes={"Màu": "Đen"}, is_active=True,
    )
    v_high = ProductVariant(
        product_id=p_approved.id, sku="TN-HIGH", price=Decimal("550000.00"),
        attributes={"Màu": "Trắng"}, is_active=True,
    )
    v_inactive = ProductVariant(
        product_id=p_approved.id, sku="TN-OFF", price=Decimal("400000.00"),
        attributes={"Màu": "Xám"}, is_active=False,
    )
    db.add_all([v_low, v_high, v_inactive])
    db.flush()

    # v_low has available = 4 - 2 = 2 (<= 5); v_high has available = 20; v_inactive should be excluded
    db.add_all([
        Inventory(variant_id=v_low.id, quantity_on_hand=4, quantity_reserved=2),
        Inventory(variant_id=v_high.id, quantity_on_hand=20, quantity_reserved=0),
        Inventory(variant_id=v_inactive.id, quantity_on_hand=0, quantity_reserved=0),
    ])

    o_delivered = Order(
        order_number="ORD-DEL-001", user_id=buyer.id, status="COMPLETED",
        total_amount=Decimal("1000000.00"), shipping_address_snapshot={"province": "TP.HCM"},
    )
    o_pending = Order(
        order_number="ORD-PEN-002", user_id=buyer.id, status="PENDING",
        total_amount=Decimal("550000.00"), shipping_address_snapshot={"province": "Hà Nội"},
    )
    o_cancelled = Order(
        order_number="ORD-CAN-003", user_id=buyer.id, status="CANCELLED",
        total_amount=Decimal("500000.00"), shipping_address_snapshot={"province": "Đà Nẵng"},
    )
    db.add_all([o_delivered, o_pending, o_cancelled])
    db.flush()

    so_delivered = ShopOrder(
        order_id=o_delivered.id, shop_id=shop.id, status="DELIVERED", subtotal_amount=Decimal("1000000.00"),
    )
    so_pending = ShopOrder(
        order_id=o_pending.id, shop_id=shop.id, status="PENDING", subtotal_amount=Decimal("550000.00"),
    )
    so_cancelled = ShopOrder(
        order_id=o_cancelled.id, shop_id=shop.id, status="CANCELLED", subtotal_amount=Decimal("500000.00"),
    )
    db.add_all([so_delivered, so_pending, so_cancelled])
    db.flush()

    oi_delivered = OrderItem(
        shop_order_id=so_delivered.id, product_id=p_approved.id, variant_id=v_low.id,
        product_name=p_approved.name, sku_snapshot=v_low.sku, attributes_snapshot=v_low.attributes,
        unit_price=Decimal("500000.00"), quantity=2, total_amount=Decimal("1000000.00"),
    )
    oi_pending = OrderItem(
        shop_order_id=so_pending.id, product_id=p_approved.id, variant_id=v_high.id,
        product_name=p_approved.name, sku_snapshot=v_high.sku, attributes_snapshot=v_high.attributes,
        unit_price=Decimal("550000.00"), quantity=1, total_amount=Decimal("550000.00"),
    )
    db.add_all([oi_delivered, oi_pending])
    db.flush()

    db.add(ProductReview(
        user_id=buyer.id, product_id=p_approved.id, order_item_id=oi_delivered.id,
        rating=4, comment="Âm thanh tốt", status="visible",
    ))
    db.commit()

    return {
        "owner": owner,
        "staff": staff,
        "inactive_staff": inactive_staff,
        "outsider": outsider,
        "shop": shop,
        "products": {"approved": p_approved, "rejected": p_rejected, "draft": p_draft},
        "variants": {"low": v_low, "high": v_high},
    }


def test_my_shops_and_roles_include_active_shop_member_but_keep_owner_guards(client, db):
    env = _seed_seller_environment(db)
    shop_id = str(env["shop"].id)

    # Owner and active staff both see the shop and receive SELLER role in /auth/me.
    for actor in (env["owner"], env["staff"]):
        shops_res = client.get("/api/v1/seller/shops", headers=_headers(actor.id))
        assert shops_res.status_code == 200
        assert [item["id"] for item in shops_res.json()] == [shop_id]

        me_res = client.get("/api/v1/auth/me", headers=_headers(actor.id))
        assert me_res.status_code == 200
        assert "SELLER" in me_res.json()["roles"]

    # Inactive member and outsider get empty shop list and no SELLER role.
    for actor in (env["inactive_staff"], env["outsider"]):
        shops_res = client.get("/api/v1/seller/shops", headers=_headers(actor.id))
        assert shops_res.status_code == 200
        assert shops_res.json() == []

        me_res = client.get("/api/v1/auth/me", headers=_headers(actor.id))
        assert me_res.status_code == 200
        assert "SELLER" not in me_res.json()["roles"]

    # Active staff still cannot mutate owner-only shop settings.
    patch_res = client.patch(
        f"/api/v1/seller/shops/{shop_id}",
        json={"name": "Hijacked Name"},
        headers=_headers(env["staff"].id),
    )
    assert patch_res.status_code == 403

    # Inviting a new member grants SELLER role automatically.
    new_member = _create_user(db, "newstaff@example.com", "New Staff")
    invite_res = client.post(
        f"/api/v1/seller/shops/{shop_id}/members",
        json={"user_id": str(new_member.id), "role": "STAFF"},
        headers=_headers(env["owner"].id),
    )
    assert invite_res.status_code == 201
    assert "SELLER" in client.get("/api/v1/auth/me", headers=_headers(new_member.id)).json()["roles"]


def test_seller_products_and_orders_status_and_search_filters(client, db):
    env = _seed_seller_environment(db)
    shop_id = env["shop"].id
    headers = _headers(env["staff"].id)

    all_products = client.get(f"/api/v1/seller/shops/{shop_id}/products", headers=headers)
    assert all_products.status_code == 200
    assert len(all_products.json()) == 3

    rejected = client.get(
        f"/api/v1/seller/shops/{shop_id}/products",
        params={"status": "rejected"},
        headers=headers,
    )
    assert rejected.status_code == 200
    assert [p["slug"] for p in rejected.json()] == ["loa-mini-reject"]

    searched = client.get(
        f"/api/v1/seller/shops/{shop_id}/products",
        params={"search": "tai nghe"},
        headers=headers,
    )
    assert searched.status_code == 200
    assert [p["slug"] for p in searched.json()] == ["tai-nghe-pro"]

    pending_orders = client.get(
        f"/api/v1/seller/shops/{shop_id}/orders",
        params={"status": "PENDING"},
        headers=headers,
    )
    assert pending_orders.status_code == 200
    body = pending_orders.json()
    assert body["total"] == 1
    assert [item["order_number"] for item in body["items"]] == ["ORD-PEN-002"]


def test_seller_low_stock_and_analytics_endpoints_and_authorization(client, db):
    env = _seed_seller_environment(db)
    shop_id = env["shop"].id

    low_res = client.get(
        f"/api/v1/seller/inventory/shops/{shop_id}/low-stock",
        params={"threshold": 5},
        headers=_headers(env["staff"].id),
    )
    assert low_res.status_code == 200
    low_items = low_res.json()
    assert len(low_items) == 1
    assert low_items[0]["sku"] == "TN-LOW"
    assert low_items[0]["quantity_on_hand"] == 4
    assert low_items[0]["quantity_reserved"] == 2
    assert low_items[0]["available_quantity"] == 2

    analytics_res = client.get(
        f"/api/v1/seller/shops/{shop_id}/analytics",
        params={"days": 30, "low_stock_threshold": 5},
        headers=_headers(env["staff"].id),
    )
    assert analytics_res.status_code == 200
    data = analytics_res.json()
    assert data["shop_id"] == str(shop_id)
    assert data["period_days"] == 30
    assert Decimal(str(data["revenue_delivered"])) == Decimal("1000000.00")
    assert Decimal(str(data["revenue_in_progress"])) == Decimal("550000.00")
    assert data["total_orders"] == 3
    assert data["orders_by_status"]["DELIVERED"] == 1
    assert data["orders_by_status"]["PENDING"] == 1
    assert data["orders_by_status"]["CANCELLED"] == 1
    assert data["cancellation_rate"] == round(1 / 3, 4)
    assert data["products_by_status"] == {"draft": 1, "pending": 0, "approved": 1, "rejected": 1}
    assert data["low_stock_variant_count"] == 1
    assert data["average_rating"] == 4.0
    assert data["review_count"] == 1
    assert len(data["top_products"]) == 1
    assert data["top_products"][0]["units_sold"] == 2
    assert len(data["lowest_rated_products"]) == 1
    assert data["lowest_rated_products"][0]["average_rating"] == 4.0

    # Outsider and unknown shop are rejected.
    assert client.get(
        f"/api/v1/seller/shops/{shop_id}/analytics",
        headers=_headers(env["outsider"].id),
    ).status_code == 403
    assert client.get(
        f"/api/v1/seller/inventory/shops/{shop_id}/low-stock",
        headers=_headers(env["outsider"].id),
    ).status_code == 403
    assert client.get(
        f"/api/v1/seller/shops/{uuid4()}/analytics",
        headers=_headers(env["owner"].id),
    ).status_code == 404


def test_seller_analytics_daily_series_and_previous_period_growth(client, db):
    env = _seed_seller_environment(db)
    shop_id = env["shop"].id
    buyer = db.query(User).filter(User.email == "buyer@example.com").one()

    # Without orders in previous 7-day window, growth percentages are None and daily_series has 7 zero-filled buckets.
    initial_res = client.get(
        f"/api/v1/seller/shops/{shop_id}/analytics",
        params={"days": 7, "low_stock_threshold": 5},
        headers=_headers(env["owner"].id),
    )
    assert initial_res.status_code == 200
    initial = initial_res.json()
    assert len(initial["daily_series"]) == 7
    assert Decimal(str(initial["previous_revenue_delivered"])) == Decimal("0.00")
    assert initial["previous_total_orders"] == 0
    assert initial["revenue_growth_pct"] is None
    assert initial["orders_growth_pct"] is None
    assert Decimal(str(initial["average_order_value"])) == Decimal("1000000.00")
    assert sum(point["total_orders"] for point in initial["daily_series"]) == initial["total_orders"]
    assert sum(Decimal(str(point["revenue_delivered"])) for point in initial["daily_series"]) == Decimal("1000000.00")

    # Seed two orders in the previous 7-day window [now - 14d, now - 7d): 1 DELIVERED (500k) + 1 CANCELLED.
    prev_ts = (datetime.now(timezone.utc) - timedelta(days=10)).replace(tzinfo=None)
    o_prev_del = Order(
        order_number="ORD-PREV-DEL-01", user_id=buyer.id, status="COMPLETED",
        total_amount=Decimal("500000.00"), shipping_address_snapshot={"province": "TP.HCM"},
    )
    o_prev_can = Order(
        order_number="ORD-PREV-CAN-02", user_id=buyer.id, status="CANCELLED",
        total_amount=Decimal("200000.00"), shipping_address_snapshot={"province": "TP.HCM"},
    )
    db.add_all([o_prev_del, o_prev_can])
    db.flush()

    so_prev_del = ShopOrder(
        order_id=o_prev_del.id, shop_id=shop_id, status="DELIVERED",
        subtotal_amount=Decimal("500000.00"), created_at=prev_ts,
    )
    so_prev_can = ShopOrder(
        order_id=o_prev_can.id, shop_id=shop_id, status="CANCELLED",
        subtotal_amount=Decimal("200000.00"), created_at=prev_ts,
    )
    db.add_all([so_prev_del, so_prev_can])
    db.commit()

    compared_res = client.get(
        f"/api/v1/seller/shops/{shop_id}/analytics",
        params={"days": 7, "low_stock_threshold": 5},
        headers=_headers(env["owner"].id),
    )
    assert compared_res.status_code == 200
    compared = compared_res.json()
    assert Decimal(str(compared["previous_revenue_delivered"])) == Decimal("500000.00")
    assert compared["previous_total_orders"] == 2
    assert compared["revenue_growth_pct"] == 100.0
    assert compared["orders_growth_pct"] == 50.0
    assert len(compared["daily_series"]) == 7
