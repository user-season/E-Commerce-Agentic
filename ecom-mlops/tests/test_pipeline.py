import json
from dataclasses import replace
from datetime import timedelta

import pytest

from recommender.evaluation import evaluate
from recommender.infrastructure.artifacts import ArtifactStore
from recommender.infrastructure.datasets import load_dataset, save_dataset
from recommender.model import ContentModel
from recommender.pipeline import promote, train
from recommender.serialization import fingerprint


def test_snapshot_round_trip_and_validation(dataset, tmp_path):
    path = tmp_path / "dataset.json"
    save_dataset(dataset, path)
    assert load_dataset(path) == dataset
    assert fingerprint(dataset) == fingerprint(load_dataset(path))
    with pytest.raises(FileExistsError):
        save_dataset(dataset, path)
    raw = json.loads(path.read_text("utf-8"))
    raw["products"].append(raw["products"][0])
    path.write_text(json.dumps(raw), "utf-8")
    with pytest.raises(ValueError, match="Duplicate"):
        load_dataset(path)


def test_future_event_rejected(dataset, tmp_path):
    event = replace(dataset.interactions[0], occurred_at=dataset.captured_at + timedelta(days=1))
    path = tmp_path / "bad.json"
    save_dataset(replace(dataset, interactions=(event,)), path)
    with pytest.raises(ValueError, match="after snapshot"):
        load_dataset(path)


def test_artifact_round_trip_and_integrity(dataset, tmp_path):
    store = ArtifactStore(tmp_path)
    model = ContentModel.fit(dataset, "v1")
    directory = store.save(model, {})
    assert store.load("v1").recommend(None, 3) == model.recommend(None, 3)
    store.promote("v1")
    assert store.load().version == "v1"
    with pytest.raises(FileExistsError):
        store.save(model, {})
    (directory / "ranking.json").write_text("{}")
    with pytest.raises(ValueError, match="checksum"):
        store.load("v1")


@pytest.mark.parametrize("version", ["../escape", "/root", "", "..", "a/b"])
def test_artifact_rejects_path_traversal(version, tmp_path):
    with pytest.raises(ValueError):
        ArtifactStore(tmp_path).load(version)


def test_train_promote_and_rollback(dataset, tmp_path):
    path = tmp_path / "dataset.json"
    save_dataset(dataset, path)
    store = ArtifactStore(tmp_path / "models")
    metadata = train(load_dataset(path), store, "v1")
    assert metadata["dataset_sha256"] == fingerprint(dataset)
    with pytest.raises(ValueError, match="evaluated users"):
        promote(store, "v1")
    promote(store, "v1", allow_unvalidated=True)
    train(load_dataset(path), store, "v2")
    promote(store, "v2", allow_unvalidated=True)
    assert store.load().version == "v2"
    promote(store, "v1", allow_unvalidated=True)
    assert store.load().version == "v1"


def test_temporal_evaluation_and_insufficient_data(dataset):
    report = evaluate(dataset, k=2)
    assert report["status"] == "evaluated"
    # The latest 20% contains only the second user's final interaction.
    assert report["evaluated_users"] == 1
    assert 0 <= report["ndcg_at_k"] <= 1
    assert 0 <= report["baseline_recall_at_k"] <= 1
    assert evaluate(replace(dataset, interactions=()))["status"] == "insufficient_data"
