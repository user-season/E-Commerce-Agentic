from dataclasses import replace
from datetime import timedelta

from fastapi.testclient import TestClient

from recommender.api import create_app
from recommender.infrastructure.artifacts import ArtifactStore
from recommender.model import ContentModel
from recommender.settings import Settings

KEY = "test-service-key-at-least-32-characters"
HEADERS = {"Authorization": f"Bearer {KEY}"}


def settings(tmp_path):
    return Settings(api_key=KEY, artifact_dir=tmp_path)


def test_api_auth_validation_and_contract(dataset, tmp_path):
    model = ContentModel.fit(dataset, "v1")
    with TestClient(create_app(settings(tmp_path), model)) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/ready").json()["model_version"] == "v1"
        assert client.post("/v1/recommendations", json={}).status_code == 401
        assert (
            client.post(
                "/v1/recommendations", json={}, headers={"Authorization": "Bearer incorrect"}
            ).status_code
            == 401
        )
        result = client.post("/v1/recommendations", json={"limit": 2}, headers=HEADERS)
        assert result.status_code == 200
        assert len(result.json()["items"]) == 2
        assert result.json()["strategy"] == "popularity"
        assert result.json()["request_id"]
        for payload in (
            {"limit": 101},
            {"user_id": "invalid"},
            {"placement": "invalid"},
            {"exclude_product_ids": ["bad"]},
        ):
            assert (
                client.post("/v1/recommendations", json=payload, headers=HEADERS).status_code == 422
            )
        pid = model.product_ids[0]
        result = client.get(f"/v1/products/{pid}/similar?limit=2", headers=HEADERS)
        assert result.status_code == 200
        assert pid not in [item["product_id"] for item in result.json()["items"]]
        assert (
            client.get(
                "/v1/products/00000000-0000-0000-0000-000000000099/similar", headers=HEADERS
            ).status_code
            == 404
        )
        spec = client.get("/openapi.json").json()
        assert "HTTPBearer" in spec["components"]["securitySchemes"]


def test_missing_or_corrupt_artifact_not_ready(tmp_path):
    with TestClient(create_app(settings(tmp_path))) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/ready").status_code == 503
        assert client.post("/v1/recommendations", json={}, headers=HEADERS).status_code == 503


def test_artifact_loading_and_expiry(dataset, tmp_path):
    store = ArtifactStore(tmp_path)
    store.save(ContentModel.fit(dataset, "v1"), {"captured_at": dataset.captured_at.isoformat()})
    store.promote("v1")
    with TestClient(create_app(settings(tmp_path))) as client:
        assert client.get("/ready").status_code == 200
    old = replace(dataset, captured_at=dataset.captured_at - timedelta(days=30), interactions=())
    store.save(ContentModel.fit(old, "old"), {"captured_at": old.captured_at.isoformat()})
    store.promote("old")
    with TestClient(create_app(settings(tmp_path))) as client:
        assert client.get("/ready").status_code == 503
        assert client.post("/v1/recommendations", json={}, headers=HEADERS).status_code == 503
