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
