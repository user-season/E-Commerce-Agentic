"""Admin job API contract tests."""

from uuid import UUID, uuid4

from pydantic import SecretStr

from app.core.config import get_settings
from app.modules.access.models import Role, UserRole
from app.modules.recommendation import router as recommendation_router
from app.modules.recommendation.models import DatasetExtractionJob


def register_admin(client, db, email: str) -> dict[str, str]:
    response = client.post("/api/v1/auth/register", json={
        "email": email,
        "password": "correct-horse-battery",
        "full_name": "Test Admin",
    })
    assert response.status_code == 201, response.text
    user_id = response.json()["id"]
    role = db.query(Role).filter_by(code="ADMIN").first()
    if role is None:
        role = Role(code="ADMIN", name="Admin")
        db.add(role)
        db.flush()
    db.add(UserRole(user_id=UUID(user_id), role_id=role.id))
    db.commit()
    token = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": "correct-horse-battery",
    }).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_create_training_job_accepts_dataset_only_and_returns_job_id(client, db, monkeypatch):
    admin = register_admin(client, db, "training-admin@example.com")
    monkeypatch.setattr(get_settings(), "RECOMMENDATION_API_KEY", SecretStr("m" * 32))
    monkeypatch.setattr(recommendation_router, "run_training_job", lambda job_id: None)
    dataset_id = str(uuid4())
    response = client.post(
        "/api/v1/admin/recommendation/training-jobs",
        headers=admin,
        json={"dataset_id": dataset_id},
    )

    assert response.status_code == 202, response.text
    assert response.json()["job_id"]
    assert "id" not in response.json()


def test_dataset_extraction_response_includes_lookback_days(client, db):
    admin = register_admin(client, db, "extraction-admin@example.com")
    user_id = client.get("/api/v1/auth/me", headers=admin).json()["id"]
    job = DatasetExtractionJob(
        requested_by=UUID(user_id),
        dataset_id="dataset-snapshot",
        lookback_days=45,
        status="succeeded",
        stage="completed",
        events=[],
    )
    db.add(job)
    db.commit()

    response = client.get("/api/v1/admin/recommendation/dataset-extractions", headers=admin)

    assert response.status_code == 200, response.text
    assert response.json()[0]["job_id"] == str(job.id)
    assert response.json()[0]["lookback_days"] == 45


def test_list_and_read_training_jobs_sync_active_remote_status_synchronously(client, db, monkeypatch):
    import httpx
    from app.modules.recommendation.models import TrainingJob
    from .test_recommendation_integration import install_recommendation_transport

    admin = register_admin(client, db, "sync-admin@example.com")
    user_id = UUID(client.get("/api/v1/auth/me", headers=admin).json()["id"])
    remote_job_id = str(uuid4())
    job = TrainingJob(
        requested_by=user_id,
        dataset_id=str(uuid4()),
        max_features=1,
        k=10,
        status="running",
        stage="polling",
        worker_id=remote_job_id,
        events=[],
    )
    db.add(job)
    db.commit()

    install_recommendation_transport(
        monkeypatch,
        lambda request: httpx.Response(200, json={
            "job_id": remote_job_id,
            "status": "succeeded",
            "model_version": "rec-synced-1",
            "artifact_path": "models/rec-synced-1/artifact.json",
            "evaluation_status": "evaluated",
            "evaluation": {"metrics": {"recall_at_10": 0.5}},
        }),
    )

    listed = client.get("/api/v1/admin/recommendation/training-jobs", headers=admin)

    assert listed.status_code == 200, listed.text
    row = listed.json()[0]
    assert row["job_id"] == str(job.id)
    assert row["status"] == "succeeded"
    assert row["stage"] == "completed"
    assert row["result"]["model_version"] == "rec-synced-1"
    assert row["events"][-1]["status"] == "succeeded"


def test_delete_dataset_extraction_removes_remote_dataset_and_local_record(client, db, monkeypatch):
    import httpx
    from .test_recommendation_integration import install_recommendation_transport

    admin = register_admin(client, db, "delete-extraction-admin@example.com")
    user_id = UUID(client.get("/api/v1/auth/me", headers=admin).json()["id"])
    dataset_id = str(uuid4())
    job = DatasetExtractionJob(
        requested_by=user_id,
        dataset_id=dataset_id,
        lookback_days=90,
        status="succeeded",
        stage="completed",
        events=[],
    )
    db.add(job)
    db.commit()

    observed = []

    def handler(request):
        observed.append((request.method, request.url.path))
        return httpx.Response(204)

    install_recommendation_transport(monkeypatch, handler)

    deleted = client.delete(f"/api/v1/admin/recommendation/dataset-extractions/{job.id}", headers=admin)

    assert deleted.status_code == 204, deleted.text
    assert observed == [("DELETE", f"/api/v1/datasets/{dataset_id}")]
    assert db.get(DatasetExtractionJob, job.id) is None


def test_delete_dataset_extraction_skips_remote_for_failed_pending_job(client, db):
    admin = register_admin(client, db, "delete-failed-admin@example.com")
    user_id = UUID(client.get("/api/v1/auth/me", headers=admin).json()["id"])
    job = DatasetExtractionJob(
        requested_by=user_id,
        dataset_id=f"pending-{uuid4()}",
        lookback_days=30,
        status="failed",
        stage="failed",
        error="No delivered purchase rows",
        events=[],
    )
    db.add(job)
    db.commit()

    deleted = client.delete(f"/api/v1/admin/recommendation/dataset-extractions/{job.id}", headers=admin)

    assert deleted.status_code == 204, deleted.text
    assert db.get(DatasetExtractionJob, job.id) is None


def test_delete_dataset_extraction_ignores_remote_404_and_blocks_active_jobs(client, db, monkeypatch):
    import httpx
    from app.modules.recommendation.models import TrainingJob
    from .test_recommendation_integration import install_recommendation_transport

    admin = register_admin(client, db, "delete-guard-admin@example.com")
    other_admin = register_admin(client, db, "other-delete-admin@example.com")
    user_id = UUID(client.get("/api/v1/auth/me", headers=admin).json()["id"])

    running_job = DatasetExtractionJob(
        requested_by=user_id,
        dataset_id=f"pending-{uuid4()}",
        lookback_days=30,
        status="running",
        stage="uploading",
        events=[],
    )
    dataset_in_use = str(uuid4())
    in_use_job = DatasetExtractionJob(
        requested_by=user_id,
        dataset_id=dataset_in_use,
        lookback_days=30,
        status="succeeded",
        stage="completed",
        events=[],
    )
    missing_remote_job = DatasetExtractionJob(
        requested_by=user_id,
        dataset_id=str(uuid4()),
        lookback_days=30,
        status="succeeded",
        stage="completed",
        events=[],
    )
    active_training = TrainingJob(
        requested_by=user_id,
        dataset_id=dataset_in_use,
        max_features=1,
        k=10,
        status="queued",
        stage="queued",
        events=[],
    )
    db.add_all([running_job, in_use_job, missing_remote_job, active_training])
    db.commit()

    install_recommendation_transport(
        monkeypatch,
        lambda request: httpx.Response(404, json={"detail": {"code": "dataset_not_found"}}),
    )

    assert client.delete(
        f"/api/v1/admin/recommendation/dataset-extractions/{running_job.id}", headers=other_admin
    ).status_code == 404

    active_resp = client.delete(
        f"/api/v1/admin/recommendation/dataset-extractions/{running_job.id}", headers=admin
    )
    assert active_resp.status_code == 409
    assert active_resp.json()["detail"]["code"] == "dataset_extraction_job_active"

    in_use_resp = client.delete(
        f"/api/v1/admin/recommendation/dataset-extractions/{in_use_job.id}", headers=admin
    )
    assert in_use_resp.status_code == 409
    assert in_use_resp.json()["detail"]["code"] == "dataset_in_use_by_training_job"

    missing_resp = client.delete(
        f"/api/v1/admin/recommendation/dataset-extractions/{missing_remote_job.id}", headers=admin
    )
    assert missing_resp.status_code == 204
    assert db.get(DatasetExtractionJob, missing_remote_job.id) is None
