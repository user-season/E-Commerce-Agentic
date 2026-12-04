from uuid import UUID

from app.modules.access.models import Role, UserRole
from app.modules.assistant.models import AssistantTurnMetric
from tests.test_marketplace_flow import register_and_login


def _make_admin(client, db, email: str = "feedback-admin@example.com"):
    admin_id, headers = register_and_login(client, email)
    role = Role(code="ADMIN", name="Admin")
    db.add(role)
    db.flush()
    db.add(UserRole(user_id=UUID(admin_id), role_id=role.id))
    db.commit()
    return UUID(admin_id), headers


def _seed_turn(db, *, owner_id: UUID, trace_id: str, mode: str = "customer") -> AssistantTurnMetric:
    metric = AssistantTurnMetric(
        trace_id=trace_id,
        owner_id=owner_id,
        mode=mode,
        model="gpt-4o-mini",
        status="ok",
        duration_ms=250,
        tool_rounds=0,
        tool_errors=0,
        input_tokens=100,
        output_tokens=50,
    )
    db.add(metric)
    db.commit()
    return metric


def test_user_can_submit_feedback_on_own_turn_only(client, db):
    user1_id, user1_headers = register_and_login(client, "fb-u1@example.com")
    _, user2_headers = register_and_login(client, "fb-u2@example.com")
    _seed_turn(db, owner_id=UUID(user1_id), trace_id="trace-own-1")

    ok = client.post(
        "/api/v1/assistant/feedback",
        json={"trace_id": "trace-own-1", "rating": "up", "note": "Rất hữu ích"},
        headers=user1_headers,
    )
    assert ok.status_code == 200
    assert ok.json() == {"trace_id": "trace-own-1", "rating": "up", "note": "Rất hữu ích"}

    other = client.post(
        "/api/v1/assistant/feedback",
        json={"trace_id": "trace-own-1", "rating": "down"},
        headers=user2_headers,
    )
    assert other.status_code == 404

    missing = client.post(
        "/api/v1/assistant/feedback",
        json={"trace_id": "trace-does-not-exist", "rating": "up"},
        headers=user1_headers,
    )
    assert missing.status_code == 404


def test_admin_ai_analytics_aggregates_feedback_and_admin_mode(client, db):
    admin_id, admin_headers = _make_admin(client, db)
    user_id, user_headers = register_and_login(client, "fb-cust@example.com")
    _seed_turn(db, owner_id=UUID(user_id), trace_id="trace-fb-1", mode="customer")
    _seed_turn(db, owner_id=UUID(user_id), trace_id="trace-fb-2", mode="customer")
    _seed_turn(db, owner_id=admin_id, trace_id="trace-fb-3", mode="admin")

    assert client.post(
        "/api/v1/assistant/feedback",
        json={"trace_id": "trace-fb-1", "rating": "up"},
        headers=user_headers,
    ).status_code == 200
    assert client.post(
        "/api/v1/assistant/feedback",
        json={"trace_id": "trace-fb-2", "rating": "down"},
        headers=user_headers,
    ).status_code == 200

    summary = client.get("/api/v1/admin/ai/overview?days=7", headers=admin_headers)
    assert summary.status_code == 200
    data = summary.json()
    assert data["feedback_up_count"] == 1
    assert data["feedback_down_count"] == 1
    assert data["satisfaction_rate"] == 0.5

    turns = client.get("/api/v1/admin/ai/turns?mode=admin", headers=admin_headers)
    assert turns.status_code == 200
    assert turns.json()["total"] == 1
    assert turns.json()["items"][0]["trace_id"] == "trace-fb-3"


def test_backend_gateway_enforces_roles_before_forwarding_to_agent(client, db, monkeypatch):
    from fastapi import Response
    from app.modules.assistant import gateway_router

    forwarded: list[tuple[str, str]] = []

    async def _fake_proxy(method, path, request, *, json_body=None, params=None):
        forwarded.append((method, path))
        return Response(content='{"ok": true}', status_code=200, media_type="application/json")

    monkeypatch.setattr(gateway_router, "_proxy_json", _fake_proxy)
    _, cust_headers = register_and_login(client, "gw-cust@example.com")
    _, admin_headers = _make_admin(client, db, email="gw-admin@example.com")

    # Unauthenticated users cannot access assistant chat or removed guest endpoints.
    assert client.post("/api/v1/assistant/chat/messages", json={"message": "hello"}).status_code == 401
    assert client.post("/api/v1/assistant/chat/guest/messages", json={"message": "hello"}).status_code == 404

    # Customer is blocked with 403 at backend BEFORE calling agent.
    assert client.post(
        "/api/v1/assistant/chat/messages",
        json={"message": "check", "mode": "admin"},
        headers=cust_headers,
    ).status_code == 403
    assert client.post(
        "/api/v1/assistant/chat/messages",
        json={"message": "check", "mode": "seller"},
        headers=cust_headers,
    ).status_code == 403
    assert client.post(
        "/api/v1/assistant/chat/actions/execute",
        json={"action_id": "11111111-1111-1111-1111-111111111111", "action_type": "advance_shop_order", "payload": {}},
        headers=cust_headers,
    ).status_code == 403
    assert forwarded == []

    # Customer allowed for customer mode; Admin allowed for admin mode.
    assert client.post(
        "/api/v1/assistant/chat/messages",
        json={"message": "tìm tai nghe", "mode": "customer"},
        headers=cust_headers,
    ).status_code == 200
    assert client.post(
        "/api/v1/assistant/chat/messages",
        json={"message": "xem health", "mode": "admin"},
        headers=admin_headers,
    ).status_code == 200
    assert forwarded == [("POST", "/chat/messages"), ("POST", "/chat/messages")]


def test_gateway_forward_headers_includes_agent_api_key_and_fails_closed(monkeypatch):
    from fastapi import HTTPException
    from starlette.requests import Request

    from app.core.config import get_settings
    from app.modules.assistant.gateway_router import _forward_headers

    req = Request({"type": "http", "headers": [(b"authorization", b"Bearer tok")], "client": ("127.0.0.1", 1234)})

    monkeypatch.setenv("AGENT_API_KEY", "")
    get_settings.cache_clear()
    try:
        try:
            _forward_headers(req)
            raise AssertionError("Expected HTTPException(503)")
        except HTTPException as exc:
            assert exc.status_code == 503

        monkeypatch.setenv("AGENT_API_KEY", "gateway-secret-key-at-least-32-chars")
        get_settings.cache_clear()
        headers = _forward_headers(req)
        assert headers["X-Agent-API-Key"] == "gateway-secret-key-at-least-32-chars"
        assert headers["Authorization"] == "Bearer tok"
    finally:
        get_settings.cache_clear()


def test_settings_rejects_short_jwt_outside_test_and_weak_prod_keys(monkeypatch):
    import pytest

    from app.core.config import get_settings

    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("JWT_SECRET", "short")
    get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="JWT_SECRET"):
            get_settings()

        monkeypatch.setenv("APP_ENV", "production")
        monkeypatch.setenv("JWT_SECRET", "a" * 32)
        monkeypatch.setenv("RECOMMENDATION_API_KEY", "b" * 32)
        monkeypatch.setenv("AGENT_API_KEY", "short-key")
        get_settings.cache_clear()
        with pytest.raises(RuntimeError, match="AGENT_API_KEY"):
            get_settings()
    finally:
        get_settings.cache_clear()
