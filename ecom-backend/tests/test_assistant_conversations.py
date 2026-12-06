"""Integration tests for AI assistant conversation persistence endpoints."""

from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select

from app.core.config import get_settings
from app.modules.access.models import Role, UserRole
from app.modules.assistant.models import AssistantMessage
from tests.test_marketplace_flow import register_and_login

TEST_AGENT_KEY = "test-agent-internal-key-at-least-32-chars"


@pytest.fixture
def configured_agent_key(monkeypatch):
    monkeypatch.setenv("AGENT_API_KEY", TEST_AGENT_KEY)
    get_settings.cache_clear()
    try:
        yield TEST_AGENT_KEY
    finally:
        get_settings.cache_clear()


def _agent_headers(user_headers: dict[str, str], api_key: str | None = TEST_AGENT_KEY) -> dict[str, str]:
    headers = dict(user_headers)
    if api_key is not None:
        headers["X-Agent-API-Key"] = api_key
    return headers


def test_internal_endpoints_require_configured_and_valid_agent_api_key(client, monkeypatch):
    _, user_headers = register_and_login(client, "agent-auth-user@example.com")
    conv_id = uuid4()

    # Unconfigured key -> 503
    monkeypatch.setenv("AGENT_API_KEY", "")
    get_settings.cache_clear()
    try:
        resp_unconfigured = client.post(
            f"/api/v1/assistant/conversations/{conv_id}/turns",
            headers=_agent_headers(user_headers, "anything"),
            json={
                "mode": "customer",
                "user_message": "Xin chào",
                "assistant_message": "Chào bạn!",
                "state": {},
            },
        )
        assert resp_unconfigured.status_code == 503
        assert resp_unconfigured.json()["detail"]["code"] == "agent_storage_not_configured"
    finally:
        get_settings.cache_clear()

    # Configured key: missing or wrong key -> 401
    monkeypatch.setenv("AGENT_API_KEY", TEST_AGENT_KEY)
    get_settings.cache_clear()
    try:
        for bad_headers in (user_headers, _agent_headers(user_headers, "wrong-key")):
            resp_post = client.post(
                f"/api/v1/assistant/conversations/{conv_id}/turns",
                headers=bad_headers,
                json={
                    "mode": "customer",
                    "user_message": "Xin chào",
                    "assistant_message": "Chào bạn!",
                    "state": {},
                },
            )
            assert resp_post.status_code == 401
            assert resp_post.json()["detail"]["code"] == "invalid_agent_api_key"

            resp_ctx = client.get(
                f"/api/v1/assistant/conversations/{conv_id}/context",
                headers=bad_headers,
            )
            assert resp_ctx.status_code == 401
    finally:
        get_settings.cache_clear()


def test_turn_persistence_context_listing_detail_and_cascade_delete(client, db, configured_agent_key):
    owner_id, owner_headers = register_and_login(client, "assistant-owner@example.com")
    _, other_headers = register_and_login(client, "assistant-other@example.com")
    conv_id = uuid4()

    # First turn creates conversation + 2 messages + opaque state atomically
    first_state = {
        "filters": {"search": "tai nghe", "max_price": "2000000", "brand": None},
        "result_ids": [str(uuid4())],
        "custom_agent_field": {"nested": True},
    }
    created = client.post(
        f"/api/v1/assistant/conversations/{conv_id}/turns",
        headers=_agent_headers(owner_headers, configured_agent_key),
        json={
            "mode": "customer",
            "user_message": "Tìm tai nghe dưới 2 triệu",
            "assistant_message": "Có 2 mẫu tai nghe phù hợp.",
            "state": first_state,
            "expect_existing": False,
        },
    )
    assert created.status_code == 201
    assert created.json()["id"] == str(conv_id)
    assert created.json()["message_count"] == 2

    # Saving again with expect_existing=False rejects ID collision (409)
    collision = client.post(
        f"/api/v1/assistant/conversations/{conv_id}/turns",
        headers=_agent_headers(owner_headers, configured_agent_key),
        json={
            "mode": "customer",
            "user_message": "dup",
            "assistant_message": "dup",
            "state": {},
            "expect_existing": False,
        },
    )
    assert collision.status_code == 409

    # Second turn appends messages and updates state
    updated_state = {
        "filters": {"search": "tai nghe", "max_price": "1500000", "brand": "Sony"},
        "pending_clarification": "Bạn thích màu nào?",
    }
    second = client.post(
        f"/api/v1/assistant/conversations/{conv_id}/turns",
        headers=_agent_headers(owner_headers, configured_agent_key),
        json={
            "mode": "customer",
            "user_message": "Lọc hãng Sony dưới 1.5 triệu",
            "assistant_message": "Đây là các mẫu Sony dưới 1.5 triệu.",
            "state": updated_state,
            "expect_existing": True,
        },
    )
    assert second.status_code == 201
    assert second.json()["message_count"] == 4

    # Context endpoint returns limited recent messages in chronological order + full state
    ctx = client.get(
        f"/api/v1/assistant/conversations/{conv_id}/context",
        params={"mode": "customer", "limit": 2},
        headers=_agent_headers(owner_headers, configured_agent_key),
    )
    assert ctx.status_code == 200
    ctx_body = ctx.json()
    assert [m["role"] for m in ctx_body["messages"]] == ["user", "assistant"]
    assert [m["content"] for m in ctx_body["messages"]] == [
        "Lọc hãng Sony dưới 1.5 triệu",
        "Đây là các mẫu Sony dưới 1.5 triệu.",
    ]
    assert ctx_body["state"] == updated_state

    # List conversations returns title from first user message, message_count, mode isolation
    listed = client.get(
        "/api/v1/assistant/conversations",
        params={"mode": "customer"},
        headers=owner_headers,
    )
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["id"] == str(conv_id)
    assert listed.json()[0]["title"] == "Tìm tai nghe dưới 2 triệu"
    assert listed.json()[0]["message_count"] == 4
    # Plain customer is forbidden from seller/admin modes; seller role still enforces mode isolation
    assert client.get(
        "/api/v1/assistant/conversations",
        params={"mode": "seller"},
        headers=owner_headers,
    ).status_code == 403
    assert client.get(
        "/api/v1/assistant/conversations",
        params={"mode": "admin"},
        headers=owner_headers,
    ).status_code == 403
    assert client.post(
        f"/api/v1/assistant/conversations/{uuid4()}/turns",
        headers=_agent_headers(owner_headers, configured_agent_key),
        json={"mode": "admin", "user_message": "x", "assistant_message": "y", "state": {}},
    ).status_code == 403
    assert client.post(
        "/api/v1/assistant/telemetry/turns",
        headers=_agent_headers(owner_headers, configured_agent_key),
        json={"trace_id": "forbid-admin-1", "mode": "admin", "status": "ok"},
    ).status_code == 403

    seller_role = db.scalar(select(Role).where(Role.code == "SELLER"))
    if seller_role is None:
        seller_role = Role(code="SELLER", name="Seller")
        db.add(seller_role)
        db.flush()
    db.add(UserRole(user_id=UUID(owner_id), role_id=seller_role.id))
    db.commit()

    assert client.get(
        "/api/v1/assistant/conversations",
        params={"mode": "seller"},
        headers=owner_headers,
    ).json() == []

    # Detail endpoint returns applied_filters (non-null only) without exposing full internal state
    detail = client.get(
        f"/api/v1/assistant/conversations/{conv_id}",
        params={"mode": "customer"},
        headers=owner_headers,
    )
    assert detail.status_code == 200
    detail_body = detail.json()
    assert detail_body["applied_filters"] == {
        "search": "tai nghe",
        "max_price": "1500000",
        "brand": "Sony",
    }
    assert len(detail_body["messages"]) == 4

    # Other user and wrong mode cannot read, write, or delete
    assert client.get(
        f"/api/v1/assistant/conversations/{conv_id}",
        headers=other_headers,
    ).status_code == 404
    assert client.get(
        f"/api/v1/assistant/conversations/{conv_id}/context",
        headers=_agent_headers(other_headers, configured_agent_key),
    ).status_code == 404
    assert client.get(
        f"/api/v1/assistant/conversations/{conv_id}/context",
        params={"mode": "seller"},
        headers=_agent_headers(owner_headers, configured_agent_key),
    ).status_code == 404
    assert client.post(
        f"/api/v1/assistant/conversations/{conv_id}/turns",
        headers=_agent_headers(other_headers, configured_agent_key),
        json={
            "mode": "customer",
            "user_message": "hijack",
            "assistant_message": "nope",
            "state": {},
            "expect_existing": True,
        },
    ).status_code == 404
    assert client.delete(
        f"/api/v1/assistant/conversations/{conv_id}",
        headers=other_headers,
    ).status_code == 404

    # Owner deletes -> 204 and messages are removed
    deleted = client.delete(
        f"/api/v1/assistant/conversations/{conv_id}",
        headers=owner_headers,
    )
    assert deleted.status_code == 204
    remaining = db.scalar(
        select(func.count(AssistantMessage.id)).where(
            AssistantMessage.conversation_id == conv_id
        )
    )
    assert remaining == 0

    # Saving with expect_existing=True after deletion returns 404 (never resurrects)
    after_delete = client.post(
        f"/api/v1/assistant/conversations/{conv_id}/turns",
        headers=_agent_headers(owner_headers, configured_agent_key),
        json={
            "mode": "customer",
            "user_message": "after delete",
            "assistant_message": "should fail",
            "state": {},
            "expect_existing": True,
        },
    )
    assert after_delete.status_code == 404


def test_oversized_state_payload_is_rejected(client, configured_agent_key):
    _, user_headers = register_and_login(client, "assistant-oversize@example.com")
    resp = client.post(
        f"/api/v1/assistant/conversations/{uuid4()}/turns",
        headers=_agent_headers(user_headers, configured_agent_key),
        json={
            "mode": "customer",
            "user_message": "hi",
            "assistant_message": "hello",
            "state": {"blob": "x" * 70_000},
        },
    )
    assert resp.status_code == 422
