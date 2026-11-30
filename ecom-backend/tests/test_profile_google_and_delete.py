from uuid import UUID

from app.core.config import get_settings
from app.modules.access.models import Role, UserRole
from app.modules.auth import auth_service
from app.modules.users.user_models import User
from tests.test_marketplace_flow import register_and_login


def test_profile_update_persists_name_and_phone_with_uniqueness(client):
    _, headers_a = register_and_login(client, "profile-a@example.com")
    _, headers_b = register_and_login(client, "profile-b@example.com")

    updated = client.patch(
        "/api/v1/users/me",
        headers=headers_a,
        json={"full_name": "Nguyen Van A", "phone": "0901234567"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["full_name"] == "Nguyen Van A"
    assert updated.json()["phone"] == "0901234567"

    me = client.get("/api/v1/auth/me", headers=headers_a)
    assert me.status_code == 200
    assert me.json()["full_name"] == "Nguyen Van A"
    assert me.json()["phone"] == "0901234567"

    conflict_resp = client.patch(
        "/api/v1/users/me",
        headers=headers_b,
        json={"full_name": "User B", "phone": "0901234567"},
    )
    assert conflict_resp.status_code == 409


def test_delete_account_deactivates_anonymizes_and_blocks_relogin(client, db):
    user_id, headers = register_and_login(client, "delete-me@example.com")

    wrong_pass = client.post(
        "/api/v1/users/me/delete",
        headers=headers,
        json={"current_password": "wrong-password", "confirmation": "XOA TAI KHOAN"},
    )
    assert wrong_pass.status_code == 400

    wrong_confirm = client.post(
        "/api/v1/users/me/delete",
        headers=headers,
        json={"current_password": "correct-horse-battery", "confirmation": "nope"},
    )
    assert wrong_confirm.status_code == 400

    deleted = client.post(
        "/api/v1/users/me/delete",
        headers=headers,
        json={"current_password": "correct-horse-battery", "confirmation": "XOA TAI KHOAN"},
    )
    assert deleted.status_code == 204

    # Existing access token immediately stops working
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401

    # Re-login with old email fails
    assert client.post(
        "/api/v1/auth/login",
        json={"email": "delete-me@example.com", "password": "correct-horse-battery"},
    ).status_code == 401

    db.expire_all()
    record = db.get(User, UUID(user_id))
    assert record is not None
    assert record.status == "deleted"
    assert record.email.endswith("@deleted.local")
    assert record.phone is None


def test_admin_cannot_self_delete(client, db):
    admin_id, headers = register_and_login(client, "admin-no-delete@example.com")
    role = Role(code="ADMIN", name="Admin")
    db.add(role)
    db.flush()
    db.add(UserRole(user_id=UUID(admin_id), role_id=role.id))
    db.commit()

    resp = client.post(
        "/api/v1/users/me/delete",
        headers=headers,
        json={"current_password": "correct-horse-battery", "confirmation": "DELETE"},
    )
    assert resp.status_code == 403


def test_google_oauth_providers_and_login_flow(client, monkeypatch):
    # Unconfigured by default
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "")
    get_settings.cache_clear()
    try:
        providers = client.get("/api/v1/auth/providers")
        assert providers.status_code == 200
        assert providers.json() == {"google_enabled": False, "google_client_id": None}

        unconfigured = client.post(
            "/api/v1/auth/google",
            json={"credential": "a.b.c.d.fake-token"},
        )
        assert unconfigured.status_code == 503

        # Configured with verified ID token
        monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")
        get_settings.cache_clear()

        providers_on = client.get("/api/v1/auth/providers")
        assert providers_on.status_code == 200
        assert providers_on.json() == {
            "google_enabled": True,
            "google_client_id": "test-google-client-id.apps.googleusercontent.com",
        }

        monkeypatch.setattr(
            auth_service,
            "verify_google_id_token",
            lambda credential, client_id: {
                "sub": "google-sub-12345",
                "email": "google.user@example.com",
                "email_verified": True,
                "name": "Google User",
                "picture": "https://lh3.googleusercontent.com/avatar.png",
            },
        )

        login_resp = client.post(
            "/api/v1/auth/google",
            json={"credential": "valid-google-id-token-payload"},
        )
        assert login_resp.status_code == 200, login_resp.text
        token = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        me = client.get("/api/v1/auth/me", headers=headers)
        assert me.status_code == 200
        assert me.json()["email"] == "google.user@example.com"
        assert me.json()["full_name"] == "Google User"
        assert me.json()["roles"] == ["CUSTOMER"]

        # Google-only account can self-delete by confirming with their email without password
        delete_resp = client.post(
            "/api/v1/users/me/delete",
            headers=headers,
            json={"confirmation": "google.user@example.com"},
        )
        assert delete_resp.status_code == 204
    finally:
        monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
        get_settings.cache_clear()


def test_auth_accounts_migration_creates_and_drops_table():
    from importlib.util import module_from_spec, spec_from_file_location
    from pathlib import Path
    from alembic.operations import Operations
    from alembic.runtime.migration import MigrationContext
    from sqlalchemy import create_engine, inspect, text

    path = Path(__file__).resolve().parents[1] / "alembic/versions/0012_auth_accounts.py"
    spec = spec_from_file_location("auth_accounts_migration", path)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)

    engine = create_engine("sqlite+pysqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE users (id CHAR(32) PRIMARY KEY, email TEXT)"))
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            # Idempotent re-run
            migration.upgrade()
        inspector = inspect(connection)
        assert inspector.has_table("auth_accounts")
        assert any(idx["name"] == "ix_auth_accounts_user_id" for idx in inspector.get_indexes("auth_accounts"))

        with Operations.context(MigrationContext.configure(connection)):
            migration.downgrade()
        assert not inspect(connection).has_table("auth_accounts")
    engine.dispose()
