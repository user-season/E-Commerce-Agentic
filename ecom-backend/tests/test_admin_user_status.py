"""Regression coverage for the account-status contract used by the admin UI."""
from uuid import UUID

import pytest
from sqlalchemy import select

from app.modules.access.models import Role, UserRole
from app.modules.admin.models import AuditLog
from app.modules.users.user_models import User
from tests.test_marketplace_flow import register_and_login


@pytest.fixture
def accounts(client, db):
    admin_id, admin = register_and_login(client, "status-admin@example.com")
    customer_id, customer = register_and_login(client, "status-customer@example.com")
    role = Role(code="ADMIN", name="Admin")
    db.add(role)
    db.flush()
    db.add(UserRole(user_id=UUID(admin_id), role_id=role.id))
    db.commit()
    return admin_id, admin, customer_id, customer


def test_admin_can_suspend_and_reactivate_user_with_audit_reason(client, db, accounts):
    admin_id, admin, customer_id, customer = accounts
    path = f"/api/v1/admin/users/{customer_id}/status"
    for before, after, reason in (
        ("active", "suspended", "Account policy violation"),
        ("suspended", "active", "Account reviewed and restored"),
    ):
        response = client.patch(path, headers=admin, json={"status": after, "reason": reason})
        assert response.status_code == 200, response.text
        assert response.json() == {"user_id": customer_id, "status": after}
        db.expire_all()
        assert db.get(User, UUID(customer_id)).status == after
        log = db.scalar(select(AuditLog).where(
            AuditLog.entity_id == UUID(customer_id),
            AuditLog.action == "user.status_changed",
            AuditLog.detail["reason"].as_string() == reason,
        ))
        assert log is not None
        assert str(log.actor_id) == admin_id
        assert log.detail == {"before": before, "after": after, "reason": reason}
        expected = 401 if after == "suspended" else 200
        assert client.get("/api/v1/auth/me", headers=customer).status_code == expected
        login = client.post("/api/v1/auth/login", json={
            "email": "status-customer@example.com", "password": "correct-horse-battery",
        })
        assert login.status_code == expected, login.text


@pytest.mark.parametrize("reason", [None, "", "ab", "a" * 501])
def test_status_update_requires_valid_reason_without_mutating_account(client, db, accounts, reason):
    _, admin, customer_id, _ = accounts
    payload = {"status": "suspended"}
    if reason is not None:
        payload["reason"] = reason
    response = client.patch(f"/api/v1/admin/users/{customer_id}/status", headers=admin, json=payload)
    assert response.status_code == 422, response.text
    assert any(error["loc"] == ["body", "reason"] for error in response.json()["detail"])
    db.expire_all()
    assert db.get(User, UUID(customer_id)).status == "active"
    assert db.scalar(select(AuditLog).where(AuditLog.entity_id == UUID(customer_id))) is None


def test_status_update_preserves_admin_and_self_suspension_guards(client, db, accounts):
    admin_id, admin, customer_id, customer = accounts
    payload = {"status": "suspended", "reason": "Account policy violation"}
    denied = client.patch(f"/api/v1/admin/users/{admin_id}/status", headers=customer, json=payload)
    assert denied.status_code == 403, denied.text
    self_suspend = client.patch(f"/api/v1/admin/users/{admin_id}/status", headers=admin, json=payload)
    assert self_suspend.status_code == 409, self_suspend.text
    db.expire_all()
    assert db.get(User, UUID(admin_id)).status == "active"
    assert db.get(User, UUID(customer_id)).status == "active"
    assert db.scalar(select(AuditLog)) is None
