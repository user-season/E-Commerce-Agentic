from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

import jwt
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent_service"))

import auth  # noqa: E402


class FakeCursor:
    def execute(self, query, params):
        self.params = params

    def fetchone(self):
        return {
            "id": 1,
            "public_id": self.params[0],
            "email": "admin@example.com",
            "full_name": "Admin",
            "role": "admin",
            "status": "active",
        }

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False


class FakeConnection:
    def cursor(self, cursor_factory=None):
        return FakeCursor()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False


def make_token(role):
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": "00000000-0000-0000-0000-000000000001",
            "role": role,
            "type": "access",
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        auth.JWT_SECRET,
        algorithm=auth.JWT_ALGORITHM,
    )


def credentials_for(role):
    return HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=make_token(role),
    )


def test_require_ops_user_accepts_active_admin(monkeypatch):
    monkeypatch.setattr(auth, "get_connection", lambda: FakeConnection())

    user = auth.require_roles("admin", "staff")(credentials_for("admin"))

    assert user["email"] == "admin@example.com"
    assert user["role"] == "admin"


def test_require_ops_user_rejects_non_ops_role(monkeypatch):
    def fail_if_called():
        raise AssertionError("database should not be queried")

    monkeypatch.setattr(auth, "get_connection", fail_if_called)

    with pytest.raises(HTTPException) as exc:
        auth.require_roles("admin", "staff")(credentials_for("customer"))

    assert exc.value.status_code == 403
