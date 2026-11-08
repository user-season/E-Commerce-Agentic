from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from recommender.api import create_app
from recommender.infrastructure.artifacts import ArtifactStore
from recommender.model import ContentModel
from recommender.pipeline import promote
from recommender.settings import Settings

KEY = "test-service-key-at-least-32-characters"


def test_corrupt_bundle_never_becomes_ready(dataset, tmp_path):
    store = ArtifactStore(tmp_path)
    directory = store.save(
        ContentModel.fit(dataset, "v1"),
        {
            "captured_at": dataset.captured_at.isoformat(),
        },
    )
    store.promote("v1")
    (directory / "ranking.json").write_text("{}")
    config = Settings(api_key=KEY, artifact_dir=tmp_path)
    with TestClient(create_app(config)) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/ready").status_code == 503


@pytest.mark.parametrize("candidate,baseline", [(0.0, 0.0), (0.1, 0.2)])
def test_quality_gate_rejects_zero_or_underperforming_candidate(
    dataset,
    tmp_path,
    candidate,
    baseline,
):
    store = ArtifactStore(tmp_path)
    store.save(
        ContentModel.fit(dataset, "v1"),
        {
            "evaluation": {
                "evaluated_users": 10,
                "ndcg_at_k": candidate,
                "baseline_ndcg_at_k": baseline,
            }
        },
    )
    with pytest.raises(ValueError, match="quality gate"):
        promote(store, "v1")
    assert not (tmp_path / "champion.json").exists()


def test_promotion_accepts_a_valid_baseline_comparison(dataset, tmp_path):
    store = ArtifactStore(tmp_path)
    store.save(
        ContentModel.fit(dataset, "v1"),
        {
            "evaluation": {
                "evaluated_users": 10,
                "ndcg_at_k": 0.3,
                "baseline_ndcg_at_k": 0.2,
            }
        },
    )
    promote(store, "v1")
    assert store.load().version == "v1"


def test_empty_catalog_not_saved(dataset, tmp_path):
    with pytest.raises(ValueError, match="empty catalog"):
        ContentModel.fit(replace(dataset, products=(), interactions=()), "v1")
    assert not (tmp_path / "v1").exists()
