"""Integration tests for Admin AI Analytics (metrics-only) and upgraded Audit Logs."""

from uuid import UUID, uuid4

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.modules.access.models import Role, UserRole
from app.modules.admin.models import AuditLog
from tests.test_marketplace_flow import register_and_login

TEST_AGENT_KEY = "test-agent-analytics-key-at-least-32-chars"


@pytest.fixture
def accounts_and_agent(client, db, monkeypatch):
    monkeypatch.setenv("AGENT_API_KEY", TEST_AGENT_KEY)
    get_settings.cache_clear()
    try:
        admin_id, admin_headers = register_and_login(client, "ai-admin@example.com")
        cust_id, cust_headers = register_and_login(client, "ai-customer@example.com")
        seller_id, seller_headers = register_and_login(client, "ai-seller@example.com")
        admin_role = Role(code="ADMIN", name="Admin")
        seller_role = Role(code="SELLER", name="Seller")
        db.add_all([admin_role, seller_role])
        db.flush()
        db.add_all([
            UserRole(user_id=UUID(admin_id), role_id=admin_role.id),
            UserRole(user_id=UUID(seller_id), role_id=seller_role.id),
        ])
        db.commit()
        yield {
            "admin_id": admin_id,
            "admin_headers": admin_headers,
            "cust_id": cust_id,
            "cust_headers": cust_headers,
            "seller_id": seller_id,
            "seller_headers": seller_headers,
            "agent_key": TEST_AGENT_KEY,
        }
    finally:
        get_settings.cache_clear()


def _agent_headers(user_headers: dict[str, str], key: str = TEST_AGENT_KEY) -> dict[str, str]:
    return {**user_headers, "X-Agent-API-Key": key}


def test_admin_ai_analytics_metrics_only_and_privacy_enforcement(client, accounts_and_agent):
    admin_headers = accounts_and_agent["admin_headers"]
    cust_headers = accounts_and_agent["cust_headers"]
    seller_headers = accounts_and_agent["seller_headers"]

    secret_user_text = "PRIVATE_USER_PROMPT_DO_NOT_LEAK_987654"
    secret_assistant_text = "PRIVATE_ASSISTANT_ANSWER_DO_NOT_LEAK_123456"

    cust_conv = uuid4()
    seller_conv = uuid4()

    # 1) Customer turn saved atomically with telemetry
    r1 = client.post(
        f"/api/v1/assistant/conversations/{cust_conv}/turns",
        headers=_agent_headers(cust_headers),
        json={
            "mode": "customer",
            "user_message": secret_user_text,
            "assistant_message": secret_assistant_text,
            "state": {"filters": {"search": "laptop"}},
            "expect_existing": False,
            "telemetry": {
                "trace_id": "trace-cust-1",
                "mode": "customer",
                "status": "ok",
                "model": "gpt-4o-mini",
                "prompt_version": "v2.0",
                "duration_ms": 820,
                "tool_rounds": 1,
                "tools_used": ["search_products", "get_product_detail"],
                "tool_errors": 0,
                "input_tokens": 1000,
                "output_tokens": 200,
                "cached_tokens": 400,
                "products_returned": 3,
                "shops_returned": 0,
            },
        },
    )
    assert r1.status_code == 201, r1.text

    # 2) Seller turn saved atomically with telemetry
    r2 = client.post(
        f"/api/v1/assistant/conversations/{seller_conv}/turns",
        headers=_agent_headers(seller_headers),
        json={
            "mode": "seller",
            "user_message": "Doanh thu shop 30 ngày",
            "assistant_message": "Doanh thu là 12 triệu.",
            "state": {},
            "expect_existing": False,
            "telemetry": {
                "trace_id": "trace-seller-1",
                "mode": "seller",
                "status": "ok",
                "model": "gpt-4o-mini",
                "prompt_version": "v2.0",
                "duration_ms": 1400,
                "tool_rounds": 2,
                "tools_used": ["get_seller_analytics", "search_products"],
                "tool_errors": 1,
                "input_tokens": 1500,
                "output_tokens": 300,
                "cached_tokens": 600,
                "products_returned": 0,
                "shops_returned": 1,
            },
        },
    )
    assert r2.status_code == 201, r2.text

    # 3) Failed turn recorded via dedicated telemetry endpoint (conversation_id does not exist in DB)
    r3 = client.post(
        "/api/v1/assistant/telemetry/turns",
        headers=_agent_headers(cust_headers),
        json={
            "trace_id": "trace-err-1",
            "conversation_id": str(uuid4()),
            "mode": "customer",
            "status": "error",
            "error_type": "TimeoutError",
            "model": "gpt-4o-mini",
            "prompt_version": "v2.0",
            "duration_ms": 9000,
            "tool_rounds": 1,
            "tools_used": ["search_products"],
            "tool_errors": 1,
            "input_tokens": 500,
            "output_tokens": 0,
            "cached_tokens": 0,
        },
    )
    assert r3.status_code == 201, r3.text
    assert r3.json() == {"trace_id": "trace-err-1", "recorded": True}

    # Duplicate trace_id is idempotent
    r3_dup = client.post(
        "/api/v1/assistant/telemetry/turns",
        headers=_agent_headers(cust_headers),
        json={"trace_id": "trace-err-1", "mode": "customer", "status": "error"},
    )
    assert r3_dup.status_code == 201
    assert r3_dup.json() == {"trace_id": "trace-err-1", "recorded": False}

    # Non-admin denied (RBAC)
    assert client.get("/api/v1/admin/ai/overview", headers=cust_headers).status_code == 403
    assert client.get("/api/v1/admin/ai/turns", headers=cust_headers).status_code == 403

    # Invalid days rejected
    assert (
        client.get("/api/v1/admin/ai/overview", params={"days": 14}, headers=admin_headers).status_code
        == 422
    )

    # Admin overview aggregates metrics accurately
    overview_resp = client.get(
        "/api/v1/admin/ai/overview",
        params={"days": 7, "mode": "all"},
        headers=admin_headers,
    )
    assert overview_resp.status_code == 200, overview_resp.text
    overview = overview_resp.json()
    assert overview["total_turns"] == 3
    assert overview["ok_turns"] == 2
    assert overview["error_turns"] == 1
    assert overview["active_users"] == 2
    assert overview["total_conversations"] == 2
    assert overview["total_messages"] == 4
    assert overview["input_tokens"] == 3000
    assert overview["output_tokens"] == 500
    assert overview["cached_tokens"] == 1000
    assert overview["by_mode"]["customer"]["turns"] == 2
    assert overview["by_mode"]["seller"]["turns"] == 1
    assert len(overview["daily_series"]) == 7
    assert overview["tool_usage"][0] == {"tool_name": "search_products", "call_count": 3}
    assert overview["errors_by_type"] == [{"error_type": "TimeoutError", "count": 1}]
    assert overview["latency_p50_ms"] == 1400.0
    assert overview["latency_p95_ms"] >= 1400.0

    # Privacy check: no private message contents appear anywhere in overview or turns responses
    assert secret_user_text not in overview_resp.text
    assert secret_assistant_text not in overview_resp.text

    # Mode filter scopes overview
    seller_overview = client.get(
        "/api/v1/admin/ai/overview",
        params={"days": 7, "mode": "seller"},
        headers=admin_headers,
    ).json()
    assert seller_overview["total_turns"] == 1
    assert seller_overview["error_turns"] == 0

    # Turns list filtering and privacy check
    turns_resp = client.get(
        "/api/v1/admin/ai/turns",
        params={"status": "error", "error_type": "TimeoutError"},
        headers=admin_headers,
    )
    assert turns_resp.status_code == 200
    turns_body = turns_resp.json()
    assert turns_body["total"] == 1
    assert turns_body["items"][0]["trace_id"] == "trace-err-1"
    assert turns_body["available_error_types"] == ["TimeoutError"]
    assert "owner_email" not in turns_body["items"][0]
    assert "user_message" not in turns_body["items"][0]
    assert secret_user_text not in turns_resp.text

    # Admin conversation inspection / deletion endpoints must NOT exist
    assert (
        client.get(f"/api/v1/admin/ai/conversations/{cust_conv}", headers=admin_headers).status_code
        == 404
    )
    assert (
        client.delete(f"/api/v1/admin/ai/conversations/{cust_conv}", headers=admin_headers).status_code
        == 404
    )

    # Admin dashboard includes AI summary fields
    dash = client.get("/api/v1/admin/dashboard", headers=admin_headers).json()
    assert dash["ai_turns_7d"] == 3
    assert dash["ai_conversations"] == 2
    assert dash["ai_error_rate_7d"] == round(1 / 3, 4)


def test_admin_audit_logs_filtering_pagination_and_csv_export(client, db, accounts_and_agent):
    admin_id = accounts_and_agent["admin_id"]
    admin_headers = accounts_and_agent["admin_headers"]
    cust_id = accounts_and_agent["cust_id"]
    cust_headers = accounts_and_agent["cust_headers"]

    # Generate 2 audit entries via real admin mutations
    r_suspend = client.patch(
        f"/api/v1/admin/users/{cust_id}/status",
        headers=admin_headers,
        json={"status": "suspended", "reason": "Spam behavior detected"},
    )
    assert r_suspend.status_code == 200
    r_restore = client.patch(
        f"/api/v1/admin/users/{cust_id}/status",
        headers=admin_headers,
        json={"status": "active", "reason": "Verified false positive"},
    )
    assert r_restore.status_code == 200

    # Non-admin denied
    assert client.get("/api/v1/admin/audit-logs", headers=cust_headers).status_code == 403
    assert client.get("/api/v1/admin/audit-logs/export", headers=cust_headers).status_code == 403

    # Filtered query returns actor_id, actor_email, detail, pagination metadata
    page_resp = client.get(
        "/api/v1/admin/audit-logs",
        params={
            "page": 1,
            "page_size": 1,
            "action": "user.",
            "entity_type": "user",
            "actor_search": "ai-admin@example.com",
        },
        headers=admin_headers,
    )
    assert page_resp.status_code == 200, page_resp.text
    page_body = page_resp.json()
    assert page_body["total"] == 2
    assert len(page_body["items"]) == 1
    first = page_body["items"][0]
    assert first["actor_id"] == admin_id
    assert first["actor_email"] == "ai-admin@example.com"
    assert first["action"] == "user.status_changed"
    assert first["detail"]["reason"] == "Verified false positive"
    assert "user.status_changed" in page_body["available_actions"]
    assert "user" in page_body["available_entity_types"]

    # Export CSV returns UTF-8 BOM CSV and records audit.exported entry
    export_resp = client.get(
        "/api/v1/admin/audit-logs/export",
        params={"action": "user.status_changed"},
        headers=admin_headers,
    )
    assert export_resp.status_code == 200
    assert export_resp.headers["content-type"].startswith("text/csv")
    csv_text = export_resp.content.decode("utf-8-sig")
    assert "actor_email" in csv_text
    assert "ai-admin@example.com" in csv_text
    assert "Spam behavior detected" in csv_text

    exported_log = db.scalar(
        select(AuditLog).where(AuditLog.action == "audit.exported")
    )
    assert exported_log is not None
    assert exported_log.detail["exported_rows"] == 2
