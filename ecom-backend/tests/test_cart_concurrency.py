"""Cart serialization invariants; SQLite verifies lock clauses, not contention behavior."""
from sqlalchemy import select

from app.modules.carts.models import Cart
from tests.test_checkout_guards import purchase


def test_cart_add_locks_cart_row_before_writing(client, db, purchase, monkeypatch):
    original_scalar = db.scalar
    cart_queries = []

    def capture_scalar(statement, *args, **kwargs):
        if any(getattr(description.get("entity"), "__name__", None) == "Cart"
               for description in statement.column_descriptions):
            cart_queries.append(statement._for_update_arg is not None)
        return original_scalar(statement, *args, **kwargs)

    monkeypatch.setattr(db, "scalar", capture_scalar)
    data = purchase
    response = client.post("/api/v1/cart/items", headers=data["buyer"], json={
        "variant_id": data["variant_id"], "quantity": 1,
    })

    assert response.status_code == 201, response.text
    assert cart_queries == [True]


def test_cart_update_locks_parent_cart_before_setting_quantity(client, db, purchase, monkeypatch):
    data = purchase
    item = client.post("/api/v1/cart/items", headers=data["buyer"], json={
        "variant_id": data["variant_id"], "quantity": 1,
    }).json()

    original_scalar = db.scalar
    cart_queries = []

    def capture_scalar(statement, *args, **kwargs):
        if any(getattr(description.get("entity"), "__name__", None) == "Cart"
               for description in statement.column_descriptions):
            cart_queries.append(statement._for_update_arg is not None)
        return original_scalar(statement, *args, **kwargs)

    monkeypatch.setattr(db, "scalar", capture_scalar)
    response = client.patch(f"/api/v1/cart/items/{item['id']}", headers=data["buyer"], json={"quantity": 5})

    assert response.status_code == 200, response.text
    assert cart_queries == [True]
