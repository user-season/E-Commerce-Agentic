"""Model registry, activation, and ranking integration tests."""

from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
API_KEY = "x" * 32
AUTH = {"X-API-Key": API_KEY}
SEED_A = "10000000-0000-0000-0000-000000000001"
CANDIDATE_B = "20000000-0000-0000-0000-000000000002"
CANDIDATE_C = "20000000-0000-0000-0000-000000000003"
CANDIDATE_D = "20000000-0000-0000-0000-000000000004"
UNKNOWN_SEED = "10000000-0000-0000-0000-000000000009"


def seed_artifact(tmp_path, monkeypatch, *, model_version="rec-test"):
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))
    from app.infrastructure.training_store import TrainingStore

    dataset_id = str(uuid4())
    artifact = {
        "artifact_schema_version": 1,
        "model_version": model_version,
        "dataset_id": dataset_id,
        "computed_at": "2026-11-13T00:00:00Z",
        "order_count": 4,
        "co_purchase_neighbors": {
            SEED_A: [
                {"product_id": CANDIDATE_B, "pair_count": 2, "confidence": 0.5, "lift": 1.4},
                {"product_id": CANDIDATE_C, "pair_count": 1, "confidence": 0.25, "lift": 0.9},
            ],
        },
        "content_neighbors": {
            SEED_A: [
                {"product_id": CANDIDATE_C, "similarity": 0.8},
                {"product_id": CANDIDATE_D, "similarity": 0.5},
            ],
        },
    }
    TrainingStore(tmp_path).save_artifact(model_version, artifact)
    return artifact


def test_model_registry_lists_and_reads_valid_artifact(tmp_path, monkeypatch):
    artifact = seed_artifact(tmp_path, monkeypatch)

    listed = client.get("/api/v1/models", headers=AUTH)
    fetched = client.get("/api/v1/models/rec-test", headers=AUTH)

    assert listed.status_code == 200
    assert listed.json() == [{
        "model_version": "rec-test",
        "dataset_id": artifact["dataset_id"],
        "computed_at": artifact["computed_at"],
        "artifact_schema_version": 1,
        "evaluation_status": "not_evaluated",
    }]
    assert fetched.status_code == 200
    assert fetched.json() == listed.json()[0]


def test_delete_model_removes_inactive_artifact_and_blocks_active_model(tmp_path, monkeypatch):
    seed_artifact(tmp_path, monkeypatch, model_version="rec-old")
    seed_artifact(tmp_path, monkeypatch, model_version="rec-live")
    assert client.put("/api/v1/deployments/active", headers=AUTH, json={"model_version": "rec-old"}).status_code == 200
    assert client.put("/api/v1/deployments/active", headers=AUTH, json={"model_version": "rec-live"}).status_code == 200

    blocked = client.delete("/api/v1/models/rec-live", headers=AUTH)
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "model_currently_active"

    deleted = client.delete("/api/v1/models/rec-old", headers=AUTH)
    assert deleted.status_code == 204
    assert not (tmp_path / "models" / "rec-old.json").exists()
    assert [m["model_version"] for m in client.get("/api/v1/models", headers=AUTH).json()] == ["rec-live"]
    assert client.get("/api/v1/deployments/active", headers=AUTH).json()["previous_model_version"] is None
    assert client.delete("/api/v1/models/rec-old", headers=AUTH).status_code == 404


def test_model_lookup_rejects_unsafe_version_as_not_found(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))

    response = client.get("/api/v1/models/../../secrets", headers=AUTH)

    assert response.status_code in (404, 422)


def test_model_registry_rejects_malformed_artifact(tmp_path, monkeypatch):
    seed_artifact(tmp_path, monkeypatch)
    from app.infrastructure.training_store import TrainingStore

    TrainingStore(tmp_path).save_artifact("rec-broken", {"model_version": "different"})

    response = client.put("/api/v1/deployments/active", headers=AUTH, json={"model_version": "rec-broken"})

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "model_artifact_invalid"
    assert client.get("/api/v1/deployments/active", headers=AUTH).status_code == 404


def test_activation_and_recommendation_combine_signals_and_exclusions(tmp_path, monkeypatch):
    seed_artifact(tmp_path, monkeypatch)

    activated = client.put("/api/v1/deployments/active", headers=AUTH, json={"model_version": "rec-test"})
    response = client.post("/api/v1/recommendations", headers=AUTH, json={
        "seed_product_ids": [SEED_A], "exclude_product_ids": [CANDIDATE_D], "limit": 3,
    })

    assert activated.status_code == 200
    assert activated.json()["model_version"] == "rec-test"
    assert response.status_code == 200
    body = response.json()
    assert body["model_version"] == "rec-test"
    assert body["strategy"] == "hybrid"
    assert [item["product_id"] for item in body["items"]] == [CANDIDATE_B, CANDIDATE_C]
    assert body["items"][0]["reasons"] == ["frequently_bought_together"]
    assert body["items"][1]["reasons"] == ["similar_content"]
    assert CANDIDATE_D not in [item["product_id"] for item in body["items"]]


def test_activation_requires_model_and_preserves_previous_on_bad_activation(tmp_path, monkeypatch):
    seed_artifact(tmp_path, monkeypatch, model_version="rec-good")
    from app.infrastructure.training_store import TrainingStore

    TrainingStore(tmp_path).save_artifact("rec-bad", {"model_version": "rec-bad"})
    assert client.put("/api/v1/deployments/active", headers=AUTH, json={"model_version": "rec-good"}).status_code == 200

    missing = client.put("/api/v1/deployments/active", headers=AUTH, json={"model_version": "missing"})
    bad = client.put("/api/v1/deployments/active", headers=AUTH, json={"model_version": "rec-bad"})
    active = client.get("/api/v1/deployments/active", headers=AUTH)

    assert missing.status_code == 404
    assert bad.status_code == 422
    assert active.json()["model_version"] == "rec-good"


def test_recommendations_require_an_active_model_and_authentication(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))
    request = {"seed_product_ids": [SEED_A], "exclude_product_ids": [], "limit": 5}

    missing_model = client.post("/api/v1/recommendations", headers=AUTH, json=request)
    unauthorized = client.post("/api/v1/recommendations", json=request)

    assert missing_model.status_code == 503
    assert missing_model.json()["detail"]["code"] == "model_unavailable"
    assert unauthorized.status_code == 401


def test_recommendations_use_content_only_and_empty_seed(tmp_path, monkeypatch):
    seed_artifact(tmp_path, monkeypatch)
    client.put("/api/v1/deployments/active", headers=AUTH, json={"model_version": "rec-test"})

    content_only = client.post("/api/v1/recommendations", headers=AUTH, json={
        "seed_product_ids": [UNKNOWN_SEED], "exclude_product_ids": [], "limit": 10,
    })
    no_seed = client.post("/api/v1/recommendations", headers=AUTH, json={
        "seed_product_ids": [], "exclude_product_ids": [], "limit": 10,
    })

    assert content_only.status_code == 200
    assert content_only.json()["strategy"] == "content_only"
    assert all("similar_content" in item["reasons"] for item in content_only.json()["items"])
    assert no_seed.status_code == 200
    assert no_seed.json()["strategy"] == "content_only"
    assert no_seed.json()["items"] == []


def test_readiness_depends_on_valid_active_model(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))
    assert client.get("/api/v1/health/ready").status_code == 503
    seed_artifact(tmp_path, monkeypatch)
    client.put("/api/v1/deployments/active", headers=AUTH, json={"model_version": "rec-test"})

    ready = client.get("/api/v1/health/ready")

    assert ready.status_code == 200
    assert ready.json() == {"status": "ready"}


def test_active_deployment_is_restored_from_storage(tmp_path, monkeypatch):
    seed_artifact(tmp_path, monkeypatch)
    client.put("/api/v1/deployments/active", headers=AUTH, json={"model_version": "rec-test"})

    monkeypatch.setenv("API_KEY", API_KEY)
    restored = client.get("/api/v1/deployments/active", headers=AUTH)

    assert restored.status_code == 200
    assert restored.json()["model_version"] == "rec-test"


def test_recommend_caches_validated_active_artifact_and_refreshes_on_activation(tmp_path, monkeypatch):
    from app.application.models import ArtifactCache, Models
    from app.infrastructure.training_store import TrainingStore

    seed_artifact(tmp_path, monkeypatch, model_version="rec-v1")
    seed_artifact(tmp_path, monkeypatch, model_version="rec-v2")
    store = TrainingStore(tmp_path)
    artifact_reads = 0
    original_get_artifact = store.get_artifact

    def counted_get_artifact(version: str):
        nonlocal artifact_reads
        artifact_reads += 1
        return original_get_artifact(version)

    monkeypatch.setattr(store, "get_artifact", counted_get_artifact)
    models = Models(store, artifact_cache=ArtifactCache(ttl_seconds=60.0))

    models.activate("rec-v1")
    assert artifact_reads == 1

    first = models.recommend([SEED_A], [], 3)
    second = models.recommend([SEED_A], [], 3)
    assert first["model_version"] == "rec-v1"
    assert second["model_version"] == "rec-v1"
    assert artifact_reads == 1

    models.activate("rec-v2")
    assert artifact_reads == 2

    third = models.recommend([SEED_A], [], 3)
    assert third["model_version"] == "rec-v2"
    assert artifact_reads == 2


def test_bootstrap_reuses_stores_per_config_and_isolates_across_dirs(tmp_path, monkeypatch):
    from app.bootstrap import _stores, clear_store_caches

    clear_store_caches()
    dir_a = tmp_path / "a"
    dir_b = tmp_path / "b"
    monkeypatch.setenv("ARTIFACT_DIR", str(dir_a))
    stores_a1 = _stores()
    stores_a2 = _stores()
    assert stores_a1[0] is stores_a2[0]
    assert stores_a1[1] is stores_a2[1]

    monkeypatch.setenv("ARTIFACT_DIR", str(dir_b))
    stores_b = _stores()
    assert stores_b[0] is not stores_a1[0]
    assert stores_b[1] is not stores_a1[1]

