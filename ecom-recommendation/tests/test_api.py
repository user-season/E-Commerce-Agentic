from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
API_KEY = "x" * 32
AUTH = {"X-API-Key": API_KEY}


def test_liveness_is_public():
    response = client.get("/api/v1/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


def test_readiness_is_explicitly_not_ready_without_active_model():
    response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.json()["detail"]["status"] == "not_ready"


def test_operational_endpoint_requires_api_key():
    response = client.get("/api/v1/models")

    assert response.status_code == 401


def sample_dataset_payload():
    return {
        "source": "commerce_backend_export",
        "snapshot_at": "2026-11-13T00:00:00Z",
        "source_range": {
            "start": "2026-01-01T00:00:00Z",
            "end": "2026-11-13T00:00:00Z",
        },
        "purchase_rows": [
            {
                "order_id": "10000000-0000-0000-0000-000000000001",
                "user_id": "40000000-0000-0000-0000-000000000001",
                "product_id": "20000000-0000-0000-0000-000000000001",
                "purchased_at": "2026-11-12T12:00:00Z",
                "quantity": 2,
            },
            {
                "order_id": "10000000-0000-0000-0000-000000000001",
                "user_id": "40000000-0000-0000-0000-000000000001",
                "product_id": "20000000-0000-0000-0000-000000000002",
                "purchased_at": "2026-11-12T12:00:00Z",
                "quantity": 1,
            },
        ],
        "catalog_rows": [
            {
                "product_id": "20000000-0000-0000-0000-000000000001",
                "name": "Product one",
                "description": "First product",
                "category_id": "30000000-0000-0000-0000-000000000001",
                "category_path": ["Root", "Category"],
                "brand_id": None,
                "brand_name": None,
                "attributes": {"material": "cotton"},
                "product_status": "APPROVED",
                "shop_status": "ACTIVE",
                "variant_status": True,
                "available_stock": 12,
            },
            {
                "product_id": "20000000-0000-0000-0000-000000000002",
                "name": "Product two",
                "description": None,
                "category_id": "30000000-0000-0000-0000-000000000001",
                "category_path": ["Root", "Category"],
                "brand_id": None,
                "brand_name": None,
                "attributes": {},
                "product_status": "APPROVED",
                "shop_status": "ACTIVE",
                "variant_status": True,
                "available_stock": 0,
            },
        ],
    }


def test_dataset_submission_persists_snapshot_and_metadata(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))

    response = client.post("/api/v1/datasets", headers=AUTH, json=sample_dataset_payload())

    assert response.status_code == 201
    created = response.json()
    assert created["status"] == "ready"
    assert created["metadata"] == {
        "dataset_id": created["dataset_id"],
        "source": "commerce_backend_export",
        "snapshot_at": "2026-11-13T00:00:00Z",
        "source_range": {
            "start": "2026-01-01T00:00:00Z",
            "end": "2026-11-13T00:00:00Z",
        },
        "schema_version": 2,
        "purchase_row_count": 2,
        "delivered_order_count": 1,
        "distinct_product_count": 2,
        "catalog_product_count": 2,
        "created_at": created["metadata"]["created_at"],
    }

    fetched = client.get(f"/api/v1/datasets/{created['dataset_id']}", headers=AUTH)
    assert fetched.status_code == 200
    assert fetched.json()["purchase_rows"] == sample_dataset_payload()["purchase_rows"]
    assert fetched.json()["catalog_rows"] == sample_dataset_payload()["catalog_rows"]
    assert fetched.json()["metadata"] == created["metadata"]


def test_dataset_deletion_removes_snapshot_and_returns_404_afterward(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))
    created = client.post("/api/v1/datasets", headers=AUTH, json=sample_dataset_payload()).json()
    dataset_id = created["dataset_id"]

    deleted = client.delete(f"/api/v1/datasets/{dataset_id}", headers=AUTH)
    assert deleted.status_code == 204
    assert deleted.content == b""

    fetched = client.get(f"/api/v1/datasets/{dataset_id}", headers=AUTH)
    assert fetched.status_code == 404
    assert fetched.json()["detail"]["code"] == "dataset_not_found"

    deleted_again = client.delete(f"/api/v1/datasets/{dataset_id}", headers=AUTH)
    assert deleted_again.status_code == 404
    assert deleted_again.json()["detail"]["code"] == "dataset_not_found"


def test_dataset_submission_rejects_missing_catalog_mapping(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))
    payload = sample_dataset_payload()
    payload["catalog_rows"] = payload["catalog_rows"][:1]

    response = client.post("/api/v1/datasets", headers=AUTH, json=payload)

    assert response.status_code == 422
    assert "catalog row" in str(response.json()["detail"]).lower()


def test_dataset_submission_requires_user_id(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))
    payload = sample_dataset_payload()
    del payload["purchase_rows"][0]["user_id"]

    response = client.post("/api/v1/datasets", headers=AUTH, json=payload)

    assert response.status_code == 422


def test_dataset_submission_rejects_unexpected_personal_data_field(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))
    payload = sample_dataset_payload()
    payload["purchase_rows"][0]["user_email"] = "customer@example.test"

    response = client.post("/api/v1/datasets", headers=AUTH, json=payload)

    assert response.status_code == 422


def test_dataset_submission_rejects_non_positive_quantity(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))
    payload = sample_dataset_payload()
    payload["purchase_rows"][0]["quantity"] = 0

    response = client.post("/api/v1/datasets", headers=AUTH, json=payload)

    assert response.status_code == 422


def test_dataset_submission_rejects_invalid_snapshot_timestamp():
    response = client.post(
        "/api/v1/datasets",
        headers=AUTH,
        json={"source": "delivered_orders", "snapshot_at": "not-a-timestamp"},
    )

    assert response.status_code == 422


def test_dataset_lookup_requires_authentication():
    response = client.get("/api/v1/datasets/00000000-0000-0000-0000-000000000001")

    assert response.status_code == 401


def test_dataset_lookup_returns_not_found_when_registry_is_unavailable():
    dataset_id = "00000000-0000-0000-0000-000000000001"

    response = client.get(f"/api/v1/datasets/{dataset_id}", headers=AUTH)

    assert response.status_code == 404
    assert response.json()["detail"] == {
        "code": "dataset_not_found",
        "dataset_id": dataset_id,
    }


def test_training_submission_rejects_unknown_dataset(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))

    response = client.post(
        "/api/v1/training-jobs",
        headers=AUTH,
        json={"dataset_id": "00000000-0000-0000-0000-000000000001"},
    )

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "dataset_not_found"


def test_training_submission_persists_completed_job_and_artifacts(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))
    dataset_response = client.post(
        "/api/v1/datasets", headers=AUTH, json=sample_dataset_payload()
    )
    dataset_id = dataset_response.json()["dataset_id"]

    response = client.post(
        "/api/v1/training-jobs", headers=AUTH, json={"dataset_id": dataset_id}
    )

    assert response.status_code == 202
    job = response.json()
    assert job["dataset_id"] == dataset_id
    assert job["status"] == "queued"

    fetched = client.get(f"/api/v1/training-jobs/{job['job_id']}", headers=AUTH)
    assert fetched.status_code == 200
    completed = fetched.json()
    assert completed["status"] == "succeeded"
    assert completed["model_version"]
    assert completed["artifact_path"]
    assert (tmp_path / completed["artifact_path"]).is_file()
    assert completed["dataset_id"] == dataset_id
    assert completed["evaluation_status"] == "not_evaluated"
    assert completed["evaluation"]["train_order_count"] == 1
    assert completed["evaluation"]["test_order_count"] == 0
    assert completed["evaluation"]["split_boundary_at"] is None
    assert completed["evaluation"]["catalog_snapshot_at"] == "2026-11-13T00:00:00Z"


def test_training_submission_persists_failure_status(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))
    dataset_response = client.post(
        "/api/v1/datasets", headers=AUTH, json=sample_dataset_payload()
    )
    dataset_id = dataset_response.json()["dataset_id"]
    from app.infrastructure import trainer

    def fail_training(dataset, dataset_id):
        raise ValueError("dataset has no usable features")

    monkeypatch.setattr(trainer, "build_recommendation_artifact", fail_training)

    response = client.post(
        "/api/v1/training-jobs", headers=AUTH, json={"dataset_id": dataset_id}
    )

    assert response.status_code == 202
    queued = response.json()
    assert queued["status"] == "queued"
    fetched = client.get(f"/api/v1/training-jobs/{queued['job_id']}", headers=AUTH)
    assert fetched.status_code == 200
    assert fetched.json()["status"] == "failed"
    assert "dataset" in fetched.json()["error"].lower()


def test_training_job_lookup_requires_authentication():
    response = client.get(
        "/api/v1/training-jobs/00000000-0000-0000-0000-000000000001"
    )

    assert response.status_code == 401


def test_training_job_lookup_returns_not_found(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))

    response = client.get(
        "/api/v1/training-jobs/00000000-0000-0000-0000-000000000001",
        headers=AUTH,
    )

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "training_job_not_found"


def test_recommendation_request_validates_limit():
    response = client.post(
        "/api/v1/recommendations",
        headers=AUTH,
        json={"seed_product_ids": [], "exclude_product_ids": [], "limit": 0},
    )

    assert response.status_code == 422


def test_recommendation_does_not_claim_results_without_model(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))
    response = client.post(
        "/api/v1/recommendations",
        headers=AUTH,
        json={"seed_product_ids": ["00000000-0000-0000-0000-000000000001"], "exclude_product_ids": [], "limit": 5},
    )

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "model_unavailable"


def test_declared_contract_includes_all_agreed_routes():
    paths = app.openapi()["paths"]

    assert set(paths) >= {
        "/api/v1/datasets",
        "/api/v1/datasets/{dataset_id}",
        "/api/v1/training-jobs",
        "/api/v1/training-jobs/{job_id}",
        "/api/v1/models",
        "/api/v1/models/{model_version}",
        "/api/v1/deployments/active",
        "/api/v1/recommendations",
        "/api/v1/health/live",
        "/api/v1/health/ready",
    }
