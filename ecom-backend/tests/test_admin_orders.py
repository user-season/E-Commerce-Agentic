from uuid import UUID

import pytest
from sqlalchemy import select

from app.modules.access.models import Role, UserRole
from app.modules.orders.models import Order
from app.modules.users.user_models import User
from tests.test_marketplace_flow import register_and_login


@pytest.fixture
def admin_order_records(client, db):
    admin_id, admin_headers = register_and_login(client, "orders-admin@example.com")
    customer_id, customer_headers = register_and_login(client, "orders-customer@example.com")
    role = Role(code="ADMIN", name="Admin")
    db.add(role)
    db.flush()
    db.add(UserRole(user_id=UUID(admin_id), role_id=role.id))
    customer = db.get(User, UUID(customer_id))
    db.add_all([
        Order(
            order_number=f"ORD-{index}",
            user_id=customer.id,
            status="PENDING",
            total_amount=100 + index,
            shipping_address_snapshot={},
        )
        for index in range(3)
    ])
    db.commit()
    return {"admin": admin_headers, "customer": customer_headers}


def test_admin_orders_are_admin_only_and_paginated(client, admin_order_records):
    path = "/api/v1/admin/orders"
    assert client.get(path).status_code == 401
    assert client.get(path, headers=admin_order_records["customer"]).status_code == 403

    first_page = client.get(path, headers=admin_order_records["admin"], params={"page": 1, "page_size": 2})
    assert first_page.status_code == 200
    payload = first_page.json()
    assert payload["page"] == 1 and payload["page_size"] == 2 and payload["total"] == 3
    assert len(payload["items"]) == 2
    assert payload["items"][0]["customer_email"] == "orders-customer@example.com"
    assert set(payload["items"][0]) == {
        "id", "order_number", "customer_email", "status", "total_amount", "created_at"
    }

    second_page = client.get(path, headers=admin_order_records["admin"], params={"page": 2, "page_size": 2})
    assert second_page.status_code == 200
    assert len(second_page.json()["items"]) == 1


@pytest.mark.parametrize("params", [{"page": 0}, {"page_size": 101}])
def test_admin_orders_reject_invalid_pagination(client, admin_order_records, params):
    response = client.get("/api/v1/admin/orders", headers=admin_order_records["admin"], params=params)
    assert response.status_code == 422


def test_admin_orders_and_shops_support_status_and_search_filters(client, db, admin_order_records):
    from app.modules.sellers.seller_models import Shop

    customer = db.scalar(select(User).where(User.email == "orders-customer@example.com"))
    db.add(
        Order(
            order_number="ORD-DELIV-99",
            user_id=customer.id,
            status="DELIVERED",
            total_amount=999,
            shipping_address_snapshot={},
        )
    )
    db.add_all([
        Shop(owner_id=customer.id, name="Alpha Active Shop", slug="alpha-active", status="active"),
        Shop(owner_id=customer.id, name="Beta Suspended Shop", slug="beta-suspended", status="suspended"),
    ])
    db.commit()

    deliv = client.get(
        "/api/v1/admin/orders",
        headers=admin_order_records["admin"],
        params={"status": "delivered", "search": "DELIV-99"},
    )
    assert deliv.status_code == 200
    assert deliv.json()["total"] == 1
    assert deliv.json()["items"][0]["order_number"] == "ORD-DELIV-99"

    susp = client.get(
        "/api/v1/admin/shops",
        headers=admin_order_records["admin"],
        params={"status": "suspended", "search": "Beta"},
    )
    assert susp.status_code == 200
    assert len(susp.json()) == 1
    assert susp.json()[0]["slug"] == "beta-suspended"
