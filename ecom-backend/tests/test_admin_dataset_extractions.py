from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select

from app.modules.access.models import Role, UserRole
from app.modules.admin.dataset_extraction_service import claim_next_extraction, run_extraction
from app.modules.admin.models import DatasetExtractionJob
from app.modules.admin.training_worker import mark_stale_extractions
from tests.test_marketplace_flow import register_and_login


def admin_headers(client, db, email: str):
    user_id, headers = register_and_login(client, email)
    role = Role(code="ADMIN", name="Admin")
    db.add(role)
    db.flush()
    db.add(UserRole(user_id=UUID(user_id), role_id=role.id))
    db.commit()
    return headers


def test_dataset_extraction_requires_admin(client, db, monkeypatch):
    _, headers = register_and_login(client, "dataset-outsider@example.com")
    monkeypatch.setattr(
        "app.modules.admin.dataset_extraction_service.source_database_url",
        lambda: "postgresql://readonly@example.test/db",
    )

    response = client.post(
        "/api/v1/admin/mlops/dataset-extractions",
        headers=headers,
        json={"lookback_days": 7},
    )

    assert response.status_code == 403


def test_admin_can_queue_and_list_dataset_extractions(client, db, monkeypatch):
    headers = admin_headers(client, db, "dataset-admin@example.com")
    monkeypatch.setattr(
        "app.modules.admin.dataset_extraction_service.source_database_url",
        lambda: "postgresql://readonly@example.test/db",
    )

    first = client.post(
        "/api/v1/admin/mlops/dataset-extractions",
        headers=headers,
        json={"lookback_days": 14},
    )
    assert first.status_code == 202, first.text
    assert first.json()["status"] == "queued"
    assert first.json()["lookback_days"] == 14
    assert first.json()["dataset_id"].startswith("snapshot-")

    second = client.post(
        "/api/v1/admin/mlops/dataset-extractions",
        headers=headers,
        json={"lookback_days": 30},
    )
    assert second.status_code == 409
    listed = client.get("/api/v1/admin/mlops/dataset-extractions", headers=headers)
    assert listed.status_code == 200
    assert [row["id"] for row in listed.json()] == [first.json()["id"]]
    assert db.scalar(select(DatasetExtractionJob).where(DatasetExtractionJob.id == UUID(first.json()["id"])))


def test_claim_next_extraction_transitions_queued_job(client, db):
    requester = UUID(register_and_login(client, "dataset-claim@example.com")[0])
    row = DatasetExtractionJob(
        requested_by=requester,
        dataset_id="snapshot-claim-test",
        lookback_days=7,
        status="queued",
        stage="queued",
        events=[],
    )
    db.add(row)
    db.commit()

    claimed = claim_next_extraction(db)

    assert claimed is not None
    assert claimed.id == row.id
    assert claimed.status == "running"
    assert claimed.heartbeat_at is not None


def test_extraction_publishes_only_complete_snapshot(client, db, monkeypatch, tmp_path):
    from recommender.domain import Dataset, Product

    requester_id, _ = register_and_login(client, "dataset-worker@example.com")
    row = DatasetExtractionJob(
        requested_by=UUID(requester_id),
        dataset_id="snapshot-worker-test",
        lookback_days=7,
        status="running",
        stage="extract_dataset",
        events=[],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    monkeypatch.setenv("RECOMMENDER_DATASET_DIR", str(tmp_path))
    monkeypatch.setattr(
        "recommender.infrastructure.postgres.extract_dataset",
        lambda *args, **kwargs: Dataset((Product("p-1", "Widget"),), (), datetime.now(UTC)),
    )
    monkeypatch.setattr(
        "recommender.serialization.dataset_bytes",
        lambda dataset: b'{"complete":true}',
    )

    run_extraction(lambda: db, row, "postgresql://readonly@example.test/db", heartbeat_interval_seconds=3600)

    snapshot = tmp_path / row.dataset_id / "snapshot.json"
    assert snapshot.read_bytes() == b'{"complete":true}'
    assert db.get(DatasetExtractionJob, row.id).status == "succeeded"
    assert not list(snapshot.parent.glob("*.tmp"))


def test_extraction_does_not_publish_if_job_was_marked_stale(client, db, monkeypatch, tmp_path):
    from recommender.domain import Dataset, Product

    requester = UUID(register_and_login(client, "dataset-stale-worker@example.com")[0])
    row = DatasetExtractionJob(
        requested_by=requester,
        dataset_id="snapshot-stale-test",
        lookback_days=7,
        status="running",
        stage="extract_dataset",
        started_at=datetime.now(UTC) - timedelta(hours=1),
        events=[],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    original_factory = lambda: db
    def extract(*args, **kwargs):
        mark_stale_extractions(original_factory, stale_after_seconds=1)
        return Dataset((Product("p-1", "Widget"),), (), datetime.now(UTC))
    monkeypatch.setenv("RECOMMENDER_DATASET_DIR", str(tmp_path))
    monkeypatch.setattr("recommender.infrastructure.postgres.extract_dataset", extract)
    run_extraction(original_factory, row, "postgresql://readonly@example.test/db", heartbeat_interval_seconds=3600)

    assert db.get(DatasetExtractionJob, row.id).status == "failed"
    assert not (tmp_path / row.dataset_id / "snapshot.json").exists()


def test_failed_snapshot_publication_preserves_existing_file(client, db, monkeypatch, tmp_path):
    from recommender.domain import Dataset, Product

    requester = UUID(register_and_login(client, "dataset-collision@example.com")[0])
    row = DatasetExtractionJob(
        requested_by=requester,
        dataset_id="snapshot-collision-test",
        lookback_days=7,
        status="running",
        stage="save_snapshot",
        events=[],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    monkeypatch.setenv("RECOMMENDER_DATASET_DIR", str(tmp_path))
    monkeypatch.setattr(
        "recommender.infrastructure.postgres.extract_dataset",
        lambda *args, **kwargs: Dataset((Product("p-1", "Widget"),), (), datetime.now(UTC)),
    )
    snapshot = tmp_path / row.dataset_id / "snapshot.json"
    snapshot.parent.mkdir(parents=True)
    snapshot.write_bytes(b"previous-valid-snapshot")

    run_extraction(lambda: db, row, "postgresql://readonly@example.test/db", heartbeat_interval_seconds=3600)

    assert db.get(DatasetExtractionJob, row.id).status == "failed"
    assert snapshot.read_bytes() == b"previous-valid-snapshot"


def test_admin_can_download_completed_dataset_snapshot(client, db, monkeypatch, tmp_path):
    headers = admin_headers(client, db, "dataset-download-admin@example.com")
    requester_id, _ = register_and_login(client, "dataset-download-requester@example.com")
    row = DatasetExtractionJob(
        requested_by=UUID(requester_id),
        dataset_id="snapshot-download-test",
        lookback_days=7,
        status="succeeded",
        stage="completed",
        events=[],
    )
    db.add(row)
    db.commit()
    snapshot = tmp_path / row.dataset_id / "snapshot.json"
    snapshot.parent.mkdir(parents=True)
    snapshot.write_text('{"products": [], "interactions": []}', encoding="utf-8")
    monkeypatch.setenv("RECOMMENDER_DATASET_DIR", str(tmp_path))

    response = client.get(
        f"/api/v1/admin/mlops/dataset-extractions/{row.id}/download",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json() == {"products": [], "interactions": []}
    assert "attachment" in response.headers["content-disposition"]
    assert "snapshot-download-test.json" in response.headers["content-disposition"]


def test_dataset_snapshot_download_requires_success_and_admin(client, db, monkeypatch, tmp_path):
    _, customer_headers = register_and_login(client, "dataset-download-outsider@example.com")
    admin = admin_headers(client, db, "dataset-download-status-admin@example.com")
    requester_id, _ = register_and_login(client, "dataset-download-queued@example.com")
    row = DatasetExtractionJob(
        requested_by=UUID(requester_id),
        dataset_id="snapshot-download-queued",
        lookback_days=7,
        status="queued",
        stage="queued",
        events=[],
    )
    db.add(row)
    db.commit()
    monkeypatch.setenv("RECOMMENDER_DATASET_DIR", str(tmp_path))

    pending = client.get(
        f"/api/v1/admin/mlops/dataset-extractions/{row.id}/download",
        headers=admin,
    )
    forbidden = client.get(
        f"/api/v1/admin/mlops/dataset-extractions/{row.id}/download",
        headers=customer_headers,
    )

    assert pending.status_code == 409
    assert forbidden.status_code == 403


def test_dataset_extraction_validates_lookback_days(client, db, monkeypatch):
    headers = admin_headers(client, db, "dataset-admin-validation@example.com")
    monkeypatch.setattr(
        "app.modules.admin.dataset_extraction_service.source_database_url",
        lambda: "postgresql://readonly@example.test/db",
    )
    for days in (0, 366):
        response = client.post(
            "/api/v1/admin/mlops/dataset-extractions",
            headers=headers,
            json={"lookback_days": days},
        )
        assert response.status_code == 422
