"""Unit tests for model lifecycle logic using an in-memory repository."""

from uuid import uuid4

import pytest

from app.application.models import Models
from app.domain.errors import (
    ActiveModelDeletionForbidden,
    ActiveModelUnavailable,
    ModelArtifactInvalid,
    ModelNotFound,
    StorageUnavailable,
)


def valid_artifact(version="rec-unit"):
    return {
        "artifact_schema_version": 1,
        "model_version": version,
        "dataset_id": str(uuid4()),
        "computed_at": "2026-11-13T00:00:00Z",
        "order_count": 3,
        "co_purchase_neighbors": {},
        "content_neighbors": {},
    }


class MemoryModelsRepository:
    def __init__(self, artifacts=None):
        self.artifacts = artifacts or {}
        self.deployment = None

    def list_artifacts(self):
        return list(self.artifacts.values())

    def get_artifact(self, version):
        return self.artifacts.get(version)

    def delete_artifact(self, version):
        return self.artifacts.pop(version, None) is not None

    def get_active_deployment(self):
        return self.deployment

    def save_active_deployment(self, document):
        self.deployment = document


def test_legacy_artifact_defaults_to_not_evaluated_in_summary_and_active_deployment():
    repository = MemoryModelsRepository({"rec-unit": valid_artifact()})
    models = Models(repository)

    assert models.get("rec-unit")["evaluation_status"] == "not_evaluated"
    models.activate("rec-unit")
    assert models.active()["evaluation_status"] == "not_evaluated"


def test_registry_omits_corrupt_artifact_but_rejects_direct_read():
    repository = MemoryModelsRepository({"rec-unit": valid_artifact(), "rec-bad": {"model_version": "rec-bad"}})
    models = Models(repository)

    assert [item["model_version"] for item in models.list()] == ["rec-unit"]
    assert models.list()[0]["dataset_id"] == repository.artifacts["rec-unit"]["dataset_id"]
    assert models.list()[0]["computed_at"] == repository.artifacts["rec-unit"]["computed_at"]
    assert models.list()[0]["evaluation_status"] == "not_evaluated"
    with pytest.raises(ModelArtifactInvalid):
        models.get("rec-bad")
    with pytest.raises(ModelNotFound):
        models.get("../outside")


def test_failed_activation_preserves_previous_model():
    repository = MemoryModelsRepository({
        "rec-good": valid_artifact("rec-good"),
        "rec-bad": {"model_version": "rec-bad"},
    })
    models = Models(repository)
    models.activate("rec-good")
    previous = repository.deployment

    with pytest.raises(ModelArtifactInvalid):
        models.activate("rec-bad")

    assert repository.deployment == previous
    assert models.active()["model_version"] == "rec-good"


def test_corrupt_deployment_record_is_reported_as_unavailable():
    repository = MemoryModelsRepository({"rec-unit": valid_artifact()})
    repository.deployment = []

    with pytest.raises(ActiveModelUnavailable):
        Models(repository).active()


def test_activation_storage_failure_is_translated(monkeypatch):
    repository = MemoryModelsRepository({"rec-unit": valid_artifact()})
    models = Models(repository)

    def fail_save(document):
        raise OSError("disk unavailable")

    monkeypatch.setattr(repository, "save_active_deployment", fail_save)
    with pytest.raises(StorageUnavailable):
        models.activate("rec-unit")


def test_delete_model_forbids_active_and_clears_previous_rollback_pointer():
    repository = MemoryModelsRepository({
        "rec-v1": valid_artifact("rec-v1"),
        "rec-v2": valid_artifact("rec-v2"),
    })
    models = Models(repository)
    models.activate("rec-v1")
    models.activate("rec-v2")

    with pytest.raises(ActiveModelDeletionForbidden):
        models.delete("rec-v2")

    models.delete("rec-v1")

    assert "rec-v1" not in repository.artifacts
    assert models.active()["model_version"] == "rec-v2"
    assert models.active()["previous_model_version"] is None

    with pytest.raises(ModelNotFound):
        models.delete("rec-v1")
