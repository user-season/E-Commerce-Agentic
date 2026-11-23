"""Model registry and customer recommendation proxy integration tests."""

from uuid import UUID, uuid4

import httpx

from app.modules.access.models import Role, UserRole

from .test_recommendation_integration import install_recommendation_transport, make_catalog_order


def register(client, email):
    password = "correct-horse-battery"
    response = client.post("/api/v1/auth/register", json={
        "email": email, "password": password, "full_name": "Test User",
    })
    assert response.status_code == 201, response.text
    token = client.post("/api/v1/auth/login", json={"email": email, "password": password}).json()["access_token"]
    return response.json()["id"], {"Authorization": f"Bearer {token}"}


def grant_admin(db, user_id):
    role = db.query(Role).filter_by(code="ADMIN").first()
    if role is None:
        role = Role(code="ADMIN", name="Admin")
        db.add(role)
        db.flush()
    db.add(UserRole(user_id=UUID(user_id), role_id=role.id))
    db.commit()


def test_admin_model_registry_and_activation_proxy(client, db, monkeypatch):
    admin_id, admin = register(client, "recommendation-admin@example.com")
    grant_admin(db, admin_id)
    model = {
        "model_version": "rec-v1",
        "dataset_id": str(uuid4()),
        "computed_at": "2026-11-14T00:00:00Z",
        "artifact_schema_version": 1,
        "evaluation_status": "not_evaluated",
    }
    active = {
        "model_version": "rec-v1",
        "previous_model_version": None,
        "activated_at": "2026-11-14T00:00:00Z",
    }

    def handler(request):
        if request.url.path == "/api/v1/models":
            return httpx.Response(200, json=[model])
        if request.url.path == "/api/v1/models/rec-v1":
            return httpx.Response(200, json=model)
        if request.url.path == "/api/v1/deployments/active" and request.method == "PUT":
            return httpx.Response(200, json=active)
        return httpx.Response(200, json={**active, "evaluation_status": "not_evaluated"})

    install_recommendation_transport(monkeypatch, handler)
    listed = client.get("/api/v1/admin/recommendation/models", headers=admin)
    fetched = client.get("/api/v1/admin/recommendation/models/rec-v1", headers=admin)
    activated = client.put(
        "/api/v1/admin/recommendation/deployments/active", headers=admin, json={"model_version": "rec-v1"}
    )
    active_read = client.get("/api/v1/admin/recommendation/deployments/active", headers=admin)

    assert listed.status_code == fetched.status_code == activated.status_code == active_read.status_code == 200
    assert listed.json()[0]["model_version"] == "rec-v1"
    assert activated.json()["previous_model_version"] is None


def test_admin_model_operations_require_admin_and_map_remote_not_found(client, db, monkeypatch):
    _, user_headers = register(client, "recommendation-nonadmin@example.com")
    admin_id, admin_headers = register(client, "recommendation-admin2@example.com")
    grant_admin(db, admin_id)

    assert client.get("/api/v1/admin/recommendation/models", headers=user_headers).status_code == 403
    install_recommendation_transport(monkeypatch, lambda request: httpx.Response(404, json={
        "detail": {"code": "model_not_found", "model_version": "rec-missing"},
    }))
    assert client.get("/api/v1/admin/recommendation/models/rec-missing", headers=admin_headers).status_code == 404


def test_customer_recommendation_uses_delivered_history_hydrates_and_filters(client, db, monkeypatch):
    _, customer = register(client, "recommendation-customer@example.com")
    customer_id = UUID(client.get("/api/v1/auth/me", headers=customer).json()["id"])
    order = make_catalog_order(db, status="DELIVERED")
    order["order"].user_id = customer_id
    candidate = make_catalog_order(db, status="CANCELLED")
    db.commit()
    seed_id = order["product"].id
    candidate_id = candidate["product"].id
    captured = {}

    def handler(request):
        import json
        captured.update(json.loads(request.content))
        return httpx.Response(200, json={
            "model_version": "rec-v1", "strategy": "hybrid",
            "items": [
                {"product_id": str(seed_id), "score": 0.99, "reasons": ["frequently_bought_together"]},
                {"product_id": str(candidate_id), "score": 0.8, "reasons": ["similar_content"]},
            ],
        })

    install_recommendation_transport(monkeypatch, handler)
    response = client.get("/api/v1/recommendations/customer/me?limit=5", headers=customer)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["model_version"] == "rec-v1"
    assert [item["product_id"] for item in body["items"]] == [str(candidate_id)]
    assert body["items"][0]["product"]["name"] == "Test product"
    assert captured["seed_product_ids"] == [str(seed_id)]
    assert str(seed_id) in captured["exclude_product_ids"]


def test_customer_recommendation_empty_history_uses_popularity_fallback(client, db, monkeypatch):
    _, customer = register(client, "recommendation-cold-start@example.com")
    popular = make_catalog_order(db, status="DELIVERED")
    db.commit()
    install_recommendation_transport(monkeypatch, lambda request: (_ for _ in ()).throw(AssertionError("unexpected call")))

    response = client.get("/api/v1/recommendations/customer/me", headers=customer)

    assert response.status_code == 200
    body = response.json()
    assert body["model_version"] is None
    assert body["strategy"] == "popularity_fallback"
    assert [item["product_id"] for item in body["items"]] == [str(popular["product"].id)]
    assert body["items"][0]["reasons"] == ["popular"]


def test_customer_recommendation_mloops_outage_uses_popularity_fallback(client, db, monkeypatch):
    customer_id, customer = register(client, "recommendation-outage@example.com")
    purchased = make_catalog_order(db, status="DELIVERED")
    purchased["order"].user_id = UUID(customer_id)
    popular = make_catalog_order(db, status="DELIVERED")
    db.commit()
    install_recommendation_transport(monkeypatch, lambda request: httpx.Response(503, json={"detail": "unavailable"}))

    response = client.get("/api/v1/recommendations/customer/me", headers=customer)

    assert response.status_code == 200
    body = response.json()
    assert body["model_version"] is None
    assert body["strategy"] == "popularity_fallback"
    assert [item["product_id"] for item in body["items"]] == [str(popular["product"].id)]
    assert str(purchased["product"].id) not in [item["product_id"] for item in body["items"]]


def test_customer_recommendation_empty_recommendation_result_uses_popularity_fallback(client, db, monkeypatch):
    customer_id, customer = register(client, "recommendation-empty-result@example.com")
    purchased = make_catalog_order(db, status="DELIVERED")
    purchased["order"].user_id = UUID(customer_id)
    popular = make_catalog_order(db, status="DELIVERED")
    db.commit()
    install_recommendation_transport(monkeypatch, lambda request: httpx.Response(200, json={
        "model_version": "rec-v1", "strategy": "hybrid", "items": [],
    }))

    response = client.get("/api/v1/recommendations/customer/me?limit=5", headers=customer)

    assert response.status_code == 200
    body = response.json()
    assert body["model_version"] is None
    assert body["strategy"] == "popularity_fallback"
    assert [item["product_id"] for item in body["items"]] == [str(popular["product"].id)]


def test_customer_recommendation_requires_authentication(client):
    assert client.get("/api/v1/recommendations/customer/me").status_code == 401
