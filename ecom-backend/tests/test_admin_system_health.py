from uuid import UUID

from app.modules.access.models import Role, UserRole
from tests.test_marketplace_flow import register_and_login


def admin_headers(client, db):
    admin_id, headers = register_and_login(client, "system-admin@example.com")
    role = Role(code="ADMIN", name="Admin")
    db.add(role)
    db.flush()
    db.add(UserRole(user_id=UUID(admin_id), role_id=role.id))
    db.commit()
    return headers


def test_system_health_requires_admin(client, db):
    _, customer_headers = register_and_login(client, "system-customer@example.com")

    assert client.get("/api/v1/admin/system/health").status_code == 401
    assert client.get("/api/v1/admin/system/health", headers=customer_headers).status_code == 403


def test_system_health_reports_probed_recommendation_db_and_worker(client, db, monkeypatch):
    from app.modules.admin import system_health

    def fake_probe(url, timeout):
        return not url.endswith("/minio/health/live")

    def fake_probe_json(url, timeout):
        assert url.endswith("/api/v1/health/details")
        return {
            "database": {"status": "active", "latency_ms": 4.2},
            "worker": {"status": "active", "last_seen_at": "2026-11-29T10:00:00+00:00"},
        }

    monkeypatch.setattr(system_health, "probe_service", fake_probe)
    monkeypatch.setattr(system_health, "probe_json", fake_probe_json)
    headers = admin_headers(client, db)
    response = client.get("/api/v1/admin/system/health", headers=headers)
    assert response.status_code == 200
    services = {item["id"]: item for item in response.json()["services"]}
    assert services["backend"]["status"] == "active"
    assert services["postgres"]["status"] == "active"
    assert services["agent"]["status"] == "active"
    assert services["recommendation"]["status"] == "active"
    assert services["minio"]["status"] == "unavailable"
    assert services["recommendation_postgres"]["status"] == "active"
    assert services["recommendation_postgres"]["latency_ms"] == 4.2
    assert services["recommendation_worker"]["status"] == "active"


def test_system_health_marks_recommendation_dependencies_unavailable_when_probe_fails(client, db, monkeypatch):
    from app.modules.admin import system_health

    monkeypatch.setattr(system_health, "probe_service", lambda url, timeout: False)
    monkeypatch.setattr(system_health, "probe_json", lambda url, timeout: None)
    headers = admin_headers(client, db)
    response = client.get("/api/v1/admin/system/health", headers=headers)
    assert response.status_code == 200
    services = {item["id"]: item for item in response.json()["services"]}
    assert services["recommendation_postgres"]["status"] == "unavailable"
    assert services["recommendation_worker"]["status"] == "unavailable"
