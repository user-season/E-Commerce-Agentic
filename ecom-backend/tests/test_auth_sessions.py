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
