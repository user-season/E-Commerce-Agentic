from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from app.modules.auth.auth_models import RefreshSession
from app.modules.users.user_models import User

API = "/api/v1/auth"
ORIGIN = "http://localhost:5173"


def _register_and_login(client):
    client.post(
        f"{API}/register",
        json={"email": "session@example.com", "password": "password123", "full_name": "Session User"},
    )
    response = client.post(
        f"{API}/login",
        json={"email": "session@example.com", "password": "password123"},
    )
    assert response.status_code == 200, response.text
    return response


def test_refresh_session_migration_creates_reversible_schema():
    migration_path = Path(__file__).resolve().parents[1] / "alembic" / "versions" / "0007_refresh_sessions.py"
    spec = spec_from_file_location("refresh_sessions_migration", migration_path)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)

    engine = create_engine("sqlite+pysqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE users (id CHAR(32) PRIMARY KEY)"))
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
        inspector = inspect(connection)
        assert inspector.has_table("refresh_sessions")
        assert {index["name"] for index in inspector.get_indexes("refresh_sessions")} == {
            "ix_refresh_sessions_user_id",
            "ix_refresh_sessions_expires_at",
        }
        assert inspector.get_unique_constraints("refresh_sessions")[0]["column_names"] == ["token_hash"]
        with Operations.context(MigrationContext.configure(connection)):
            migration.downgrade()
        assert not inspect(connection).has_table("refresh_sessions")
    engine.dispose()


def test_login_sets_seven_day_httponly_refresh_cookie(client):
    response = _register_and_login(client)

    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert "max-age=604800" in cookie
    assert response.json()["access_token"]


def test_refresh_rotates_cookie_and_invalidates_previous_token(client):
    login = _register_and_login(client)
    old_cookie = client.cookies.get("refresh_token")

    refreshed = client.post(f"{API}/refresh", headers={"Origin": ORIGIN})

    assert refreshed.status_code == 200, refreshed.text
    assert refreshed.json()["access_token"] != login.json()["access_token"]
    new_cookie = client.cookies.get("refresh_token")
    assert new_cookie and new_cookie != old_cookie

    client.cookies.set("refresh_token", old_cookie)
    rejected = client.post(f"{API}/refresh", headers={"Origin": ORIGIN})
    assert rejected.status_code == 401
    client.cookies.set("refresh_token", new_cookie)
    assert client.get(
        f"{API}/me",
        headers={"Authorization": f"Bearer {refreshed.json()['access_token']}"},
    ).status_code == 200


def test_refresh_requires_an_allowed_origin(client):
    _register_and_login(client)

    response = client.post(f"{API}/refresh", headers={"Origin": "https://untrusted.example"})

    assert response.status_code == 403


def test_refresh_rejects_expired_session(client, db):
    _register_and_login(client)
    session = db.query(RefreshSession).one()
    session.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.commit()

    response = client.post(f"{API}/refresh", headers={"Origin": ORIGIN})

    assert response.status_code == 401


def test_logout_revokes_session_and_clears_cookie(client, db):
    _register_and_login(client)

    response = client.post(f"{API}/logout", headers={"Origin": ORIGIN})

    assert response.status_code == 204
    assert "max-age=0" in response.headers["set-cookie"].lower()
    session = db.query(RefreshSession).one()
    assert session.revoked_at is not None
    assert client.post(f"{API}/refresh", headers={"Origin": ORIGIN}).status_code == 401


def test_refresh_fails_when_user_becomes_inactive(client, db):
    _register_and_login(client)
    user = db.query(User).filter_by(email="session@example.com").one()
    user.status = "suspended"
    db.commit()

    response = client.post(f"{API}/refresh", headers={"Origin": ORIGIN})

    assert response.status_code == 401


def test_change_password_verifies_current_password_and_revokes_refresh_sessions(client, db):
    login = _register_and_login(client)
    refresh_cookie = client.cookies.get("refresh_token")
    user = db.query(User).filter_by(email="session@example.com").one()
    old_hash = user.password_hash
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    changed = client.post(
        f"{API}/change-password",
        json={"current_password": "wrong-password", "new_password": "new-secure-password"},
        headers=headers,
    )
    assert changed.status_code == 400
    assert user.password_hash == old_hash
    assert db.query(RefreshSession).one().revoked_at is None

    changed = client.post(
        f"{API}/change-password",
        json={"current_password": "password123", "new_password": "new-secure-password"},
        headers=headers,
    )
    assert changed.status_code == 204
    assert db.query(RefreshSession).one().revoked_at is not None
    assert "max-age=0" in changed.headers["set-cookie"].lower()
    assert client.cookies.get("refresh_token") != refresh_cookie
    assert client.get(f"{API}/me", headers=headers).status_code == 200
    assert client.post(f"{API}/refresh", headers={"Origin": ORIGIN}).status_code == 401

    old_login = client.post(
        f"{API}/login",
        json={"email": "session@example.com", "password": "password123"},
    )
    new_login = client.post(
        f"{API}/login",
        json={"email": "session@example.com", "password": "new-secure-password"},
    )
    assert old_login.status_code == 401
    assert new_login.status_code == 200


def test_change_password_requires_authentication_and_valid_password_length(client):
    endpoint = f"{API}/change-password"
    assert client.post(
        endpoint,
        json={"current_password": "current-password", "new_password": "new-password-long"},
    ).status_code == 401

    login = _register_and_login(client)
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    for password in ("a" * 11, "a" * 129):
        response = client.post(
            endpoint,
            json={"current_password": "password123", "new_password": password},
            headers=headers,
        )
        assert response.status_code == 422

    valid = client.post(
        endpoint,
        json={"current_password": "password123", "new_password": "a" * 128},
        headers=headers,
    )
    assert valid.status_code == 204


def test_change_password_rejects_missing_current_password(client):
    login = _register_and_login(client)
    response = client.post(
        f"{API}/change-password",
        json={"new_password": "new-password-long"},
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
    )
    assert response.status_code == 422


def test_change_password_without_authentication_does_not_modify_sessions(client, db):
    _register_and_login(client)
    user = db.query(User).filter_by(email="session@example.com").one()
    old_hash = user.password_hash

    response = client.post(
        f"{API}/change-password",
        json={"current_password": "password123", "new_password": "new-secure-password"},
    )

    assert response.status_code == 401
    assert user.password_hash == old_hash
    assert db.query(RefreshSession).one().revoked_at is None
