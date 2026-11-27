"""Direct (buy-now) checkout tests: quote consent, cart isolation, idempotency, and guards."""
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select

from app.modules.catalog.models import Category, ProductVariant
from app.modules.inventory.models import Inventory
from app.modules.orders.models import Order, OrderItem, ShopOrder
from app.modules.payments.models import Payment
from app.modules.sellers.seller_models import Shop
from tests.test_marketplace_flow import (
    create_approved_category_product,
    create_seller_shop,
    register_and_login,
)


@pytest.fixture
def direct_purchase(client, db):
    admin, seller, shop_id = create_seller_shop(client, db, "direct-checkout")
    category_id, product_id = create_approved_category_product(
        client, admin, seller, shop_id, "direct-checkout",
    )
    variant_id = client.get(f"/api/v1/products/{product_id}").json()["variants"][0]["id"]
    stock = db.scalar(select(Inventory).where(Inventory.variant_id == UUID(variant_id)))
    stock.quantity_on_hand = 5
    db.commit()

    _, buyer = register_and_login(client, "direct-buyer@example.com")
    _, outsider = register_and_login(client, "direct-outsider@example.com")
    address = client.post("/api/v1/users/me/addresses", headers=buyer, json={
        "recipient_name": "Direct Buyer",
        "recipient_phone": "0912345678",
        "province": "HCM",
        "district": "1",
        "ward": "Ben Nghe",
        "address_line": "123 Le Loi",
    })
    assert address.status_code == 201, address.text
    address_id = address.json()["id"]
    quote_payload = {
        "address_id": address_id,
        "payment_method": "COD",
        "variant_id": variant_id,
        "quantity": 2,
    }
    return {
        "admin": admin,
        "seller": seller,
        "buyer": buyer,
        "outsider": outsider,
        "shop_id": shop_id,
        "category_id": category_id,
        "product_id": product_id,
        "variant_id": variant_id,
        "address_id": address_id,
        "quote_payload": quote_payload,
    }


def test_direct_quote_is_read_only_and_computes_total(client, db, direct_purchase):
    response = client.post(
        "/api/v1/checkout/direct/quote",
        headers=direct_purchase["buyer"],
        json=direct_purchase["quote_payload"],
    )
    assert response.status_code == 200, response.text
    quote = response.json()
    assert quote["subtotal_amount"] == "50.00"
    assert quote["shipping_amount"] == "0.00"
    assert quote["total_amount"] == "50.00"
    assert quote["shipping_policy"] == "FREE_SHIPPING"
    assert quote["line"] == {
        "variant_id": direct_purchase["variant_id"],
        "quantity": 2,
        "unit_price": "25.00",
        "total_amount": "50.00",
    }
    assert db.scalar(select(func.count()).select_from(Order)) == 0
    stock = db.scalar(
        select(Inventory).where(Inventory.variant_id == UUID(direct_purchase["variant_id"]))
    )
    assert stock.quantity_reserved == 0


def test_direct_checkout_succeeds_without_cart_and_leaves_existing_cart_untouched(
    client, db, direct_purchase,
):
    # Pre-populate the buyer's cart with the SAME variant to prove complete isolation.
    added = client.post(
        "/api/v1/cart/items",
        headers=direct_purchase["buyer"],
        json={"variant_id": direct_purchase["variant_id"], "quantity": 1},
    )
    assert added.status_code == 201, added.text

    quote = client.post(
        "/api/v1/checkout/direct/quote",
        headers=direct_purchase["buyer"],
        json=direct_purchase["quote_payload"],
    ).json()

    payload = {
        **direct_purchase["quote_payload"],
        "expected_total": quote["total_amount"],
        "quote_token": quote["quote_token"],
        "idempotency_key": str(uuid4()),
    }
    order_res = client.post(
        "/api/v1/checkout/direct",
        headers=direct_purchase["buyer"],
        json=payload,
    )
    assert order_res.status_code == 201, order_res.text
    order_body = order_res.json()
    assert order_body["total_amount"] == "50.00"
    assert order_body["shipping_amount"] == "0.00"
    assert order_body["shipping_policy"] == "FREE_SHIPPING"

    # Inventory reserved only for the direct checkout quantity (2).
    stock = db.scalar(
        select(Inventory).where(Inventory.variant_id == UUID(direct_purchase["variant_id"]))
    )
    db.refresh(stock)
    assert stock.quantity_reserved == 2

    # Order item reflects direct checkout quantity and price.
    order_item = db.scalar(select(OrderItem))
    assert order_item is not None
    assert order_item.quantity == 2
    assert order_item.total_amount == Decimal("50.00")

    # Payment recorded as COD PENDING.
    payment = db.scalar(select(Payment))
    assert payment is not None
    assert payment.method == "COD"
    assert payment.amount == Decimal("50.00")

    # Existing cart item was NOT deleted or altered.
    cart_items = client.get("/api/v1/cart", headers=direct_purchase["buyer"]).json()["items"]
    assert len(cart_items) == 1
    assert cart_items[0]["variant_id"] == direct_purchase["variant_id"]
    assert cart_items[0]["quantity"] == 1


def test_direct_checkout_idempotency_replay_and_conflict(client, db, direct_purchase):
    quote = client.post(
        "/api/v1/checkout/direct/quote",
        headers=direct_purchase["buyer"],
        json=direct_purchase["quote_payload"],
    ).json()
    payload = {
        **direct_purchase["quote_payload"],
        "expected_total": quote["total_amount"],
        "quote_token": quote["quote_token"],
        "idempotency_key": str(uuid4()),
    }

    first = client.post("/api/v1/checkout/direct", headers=direct_purchase["buyer"], json=payload)
    assert first.status_code == 201, first.text
    second = client.post("/api/v1/checkout/direct", headers=direct_purchase["buyer"], json=payload)
    assert second.status_code == 201, second.text
    assert second.json() == first.json()
    assert db.scalar(select(func.count()).select_from(Order)) == 1
    assert db.scalar(select(func.count()).select_from(ShopOrder)) == 1

    # Reusing the same idempotency_key with changed quantity must fail with 409.
    conflict_res = client.post(
        "/api/v1/checkout/direct",
        headers=direct_purchase["buyer"],
        json={**payload, "quantity": 1},
    )
    assert conflict_res.status_code == 409
    assert "Idempotency" in conflict_res.json()["detail"]


def test_direct_checkout_rejects_price_change_until_requoted(client, db, direct_purchase):
    quote = client.post(
        "/api/v1/checkout/direct/quote",
        headers=direct_purchase["buyer"],
        json=direct_purchase["quote_payload"],
    ).json()
    payload = {
        **direct_purchase["quote_payload"],
        "expected_total": quote["total_amount"],
        "quote_token": quote["quote_token"],
        "idempotency_key": str(uuid4()),
    }

    variant = db.get(ProductVariant, UUID(direct_purchase["variant_id"]))
    variant.price = Decimal("35.00")
    db.commit()

    rejected = client.post("/api/v1/checkout/direct", headers=direct_purchase["buyer"], json=payload)
    assert rejected.status_code == 409
    assert "prices changed" in rejected.json()["detail"]
    assert db.scalar(select(func.count()).select_from(Order)) == 0

    fresh_quote = client.post(
        "/api/v1/checkout/direct/quote",
        headers=direct_purchase["buyer"],
        json=direct_purchase["quote_payload"],
    ).json()
    assert fresh_quote["total_amount"] == "70.00"
    accepted = client.post(
        "/api/v1/checkout/direct",
        headers=direct_purchase["buyer"],
        json={
            **payload,
            "expected_total": fresh_quote["total_amount"],
            "quote_token": fresh_quote["quote_token"],
        },
    )
    assert accepted.status_code == 201, accepted.text
    assert accepted.json()["total_amount"] == "70.00"


def test_direct_checkout_guards_stock_vacation_category_and_address(client, db, direct_purchase):
    # Insufficient stock
    over_stock = client.post(
        "/api/v1/checkout/direct/quote",
        headers=direct_purchase["buyer"],
        json={**direct_purchase["quote_payload"], "quantity": 10},
    )
    assert over_stock.status_code == 409

    # Address not owned by outsider
    outsider_res = client.post(
        "/api/v1/checkout/direct/quote",
        headers=direct_purchase["outsider"],
        json=direct_purchase["quote_payload"],
    )
    assert outsider_res.status_code == 404

    # Shop on vacation
    shop = db.get(Shop, UUID(direct_purchase["shop_id"]))
    shop.is_on_vacation = True
    db.commit()
    vac_res = client.post(
        "/api/v1/checkout/direct/quote",
        headers=direct_purchase["buyer"],
        json=direct_purchase["quote_payload"],
    )
    assert vac_res.status_code == 409
    shop.is_on_vacation = False

    # Inactive category
    category = db.get(Category, UUID(direct_purchase["category_id"]))
    category.is_active = False
    db.commit()
    cat_res = client.post(
        "/api/v1/checkout/direct/quote",
        headers=direct_purchase["buyer"],
        json=direct_purchase["quote_payload"],
    )
    assert cat_res.status_code == 409
