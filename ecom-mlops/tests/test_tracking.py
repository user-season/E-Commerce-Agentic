from functools import partial

import pytest

from recommender.infrastructure.artifacts import ArtifactStore
from recommender.infrastructure.tracking import track_training
from recommender.pipeline import train


def test_training_tracks_metrics_and_complete_model_bundle(dataset, tmp_path, monkeypatch):
    mlflow = pytest.importorskip("mlflow")
    pytest.importorskip("alembic", reason="Full optional [tracking] dependencies are required")
    monkeypatch.chdir(tmp_path)
    tracking_uri = f"sqlite:///{(tmp_path / 'tracking.db').as_posix()}"
    train(
        dataset,
        ArtifactStore(tmp_path / "models"),
        "tracked-v1",
        tracker=partial(track_training, tracking_uri),
    )
    client = mlflow.MlflowClient(tracking_uri=tracking_uri)
    experiment = client.get_experiment_by_name("ecom-recommendation")
    runs = client.search_runs([experiment.experiment_id])
    assert len(runs) == 1
    assert runs[0].data.tags["model_version"] == "tracked-v1"
    assert runs[0].data.metrics["evaluated_users"] == 1
    assert {item.path for item in client.list_artifacts(runs[0].info.run_id, "model")} == {
        "model/features.npz",
        "model/ranking.json",
        "model/manifest.json",
    }


def test_pipeline_supports_an_injected_tracker(dataset, tmp_path):
    calls = []

    def tracker(directory, metadata):
        calls.append((directory, metadata))
        return "test-run"

    train(dataset, ArtifactStore(tmp_path), "v1", tracker=tracker)
    assert calls[0][0] == tmp_path / "v1"
    assert calls[0][1]["products"] == len(dataset.products)
