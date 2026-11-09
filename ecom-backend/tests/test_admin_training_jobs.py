from uuid import UUID

import pytest
from sqlalchemy import select

from app.modules.access.models import Role, UserRole
from app.modules.admin.models import TrainingJob
from app.modules.users.user_models import User
from tests.test_marketplace_flow import register_and_login


@pytest.fixture
def admin_account(client, db):
    admin_id, headers = register_and_login(client, "training-admin@example.com")
    user = db.scalar(select(User).where(User.id == UUID(admin_id)))
    role = Role(code="ADMIN", name="Admin")
    db.add(role)
    db.flush()
    db.add(UserRole(user_id=user.id, role_id=role.id))
    db.commit()
    return headers


def test_admin_can_create_and_read_training_job(client, db, admin_account, monkeypatch, tmp_path):
    from app.modules.admin import training_service

    monkeypatch.setattr(training_service, "validate_dataset_path", lambda *args: None)
    response = client.post(
        "/api/v1/admin/mlops/training-jobs",
        headers=admin_account,
        json={"dataset_id": "fixture-2026-11-09", "max_features": 5000, "k": 5},
    )
    assert response.status_code == 202, response.text
    created = response.json()
    assert created["status"] == "queued"
    assert created["stage"] == "queued"
    assert created["dataset_id"] == "fixture-2026-11-09"
    assert created["max_features"] == 5000
    assert created["k"] == 5

    db.expire_all()
    row = db.get(TrainingJob, UUID(created["id"]))
    assert row is not None
    detail = client.get(f"/api/v1/admin/mlops/training-jobs/{created['id']}", headers=admin_account)
    assert detail.status_code == 200
    assert detail.json() == created


def test_training_job_endpoints_require_admin(client, db, monkeypatch):
    _, customer = register_and_login(client, "training-customer@example.com")
    from app.modules.admin import training_service

    monkeypatch.setattr(training_service, "validate_dataset_path", lambda *args: None)
    payload = {"dataset_id": "fixture-2026-11-09", "max_features": 5000, "k": 5}
    assert client.post("/api/v1/admin/mlops/training-jobs", headers=customer, json=payload).status_code == 403
    assert client.get("/api/v1/admin/mlops/training-jobs").status_code == 401


def test_training_job_request_validates_dataset_id_and_parameters(client, admin_account):
    invalid = client.post(
        "/api/v1/admin/mlops/training-jobs",
        headers=admin_account,
        json={"dataset_id": "../snapshot.json", "max_features": 99, "k": 0},
    )
    assert invalid.status_code == 422


def test_training_job_logs_stage_updates_and_terminal_result(db, admin_account):
    from app.modules.admin.training_service import claim_next_job, create_training_job, record_job_event

    admin_id = db.scalar(select(User.id).where(User.email == "training-admin@example.com"))
    row = create_training_job(db, admin_id, "fixture-2026-11-09", 5000, 5)
    claim_next_job(db, "worker-test")
    record_job_event(db, row.id, "validate_dataset", "running")
    record_job_event(db, row.id, "evaluate", "running")
    record_job_event(db, row.id, "evaluate", "completed", result={"ndcg_at_k": 0.5})
    db.refresh(row)
    assert row.status == "running"
    assert row.stage == "evaluate"
    assert row.result == {"ndcg_at_k": 0.5}
    assert [event["stage"] for event in row.events] == ["queued", "validate_dataset", "validate_dataset", "evaluate", "evaluate"]


def test_worker_claims_one_job_and_marks_failure(db):
    from app.modules.admin.training_service import claim_next_job, create_training_job, fail_job

    user = User(email="worker-admin@example.com", password_hash="not-a-login", full_name="Worker")
    db.add(user)
    db.flush()
    row = create_training_job(db, user.id, "fixture-2026-11-09", 5000, 5)
    claimed = claim_next_job(db, "worker-1")
    assert claimed.id == row.id
    assert claimed.status == "running"
    assert claim_next_job(db, "worker-2") is None
    fail_job(db, row.id, "fixture failure")
    db.refresh(row)
    assert row.status == "failed"
    assert row.error == "fixture failure"
    assert row.finished_at is not None
