from uuid import uuid4

from app.application.models import Models
from app.infrastructure.metadata_db import MetadataDatabase
from app.infrastructure.metadata_stores import (
    DatasetMetadataStore,
    TrainingMetadataStore,
)


class MemoryObjectStore:
    def __init__(self):
        self.objects = {}

    def put_json(self, object_key, document):
        self.objects[object_key] = document

    def get_json(self, object_key):
        return self.objects.get(object_key)

    def put_bytes(self, object_key, payload, content_type):
        self.objects[object_key] = payload

    def get_bytes(self, object_key):
        return self.objects.get(object_key)

    def delete(self, object_key):
        self.objects.pop(object_key, None)


def test_dataset_metadata_store_keeps_snapshot_in_object_storage():
    database = MetadataDatabase("sqlite+pysqlite:///:memory:")
    objects = MemoryObjectStore()
    store = DatasetMetadataStore(database, objects)
    dataset_id = uuid4()
    document = {
        "dataset_id": str(dataset_id),
        "status": "ready",
        "metadata": {
            "purchase_row_count": 2,
            "created_at": "2026-11-21T00:00:00Z",
        },
        "purchase_rows": [{"product_id": "one"}],
        "catalog_rows": [{"product_id": "one"}],
    }

    store.save(dataset_id, document)

    object_key = f"datasets/{dataset_id}/snapshot.json"
    assert objects.objects[object_key] == document
    assert store.get(dataset_id) == document


def test_dataset_metadata_store_delete_removes_manifest_batches_and_record():
    database = MetadataDatabase("sqlite+pysqlite:///:memory:")
    objects = MemoryObjectStore()
    store = DatasetMetadataStore(database, objects)
    dataset_id = uuid4()
    batch_key = f"datasets/{dataset_id}/batches/purchases/0.parquet"
    objects.put_bytes(batch_key, b"parquet-bytes", "application/vnd.apache.parquet")
    store.save(
        dataset_id,
        {
            "dataset_id": str(dataset_id),
            "status": "ready",
            "metadata": {"purchase_row_count": 1, "created_at": "2026-11-21T00:00:00Z"},
            "manifest": {
                "format": "parquet_batches",
                "batches": [{"kind": "purchases", "batch_index": 0, "object_key": batch_key}],
            },
        },
    )

    assert store.delete(dataset_id) is True
    assert store.get(dataset_id) is None
    assert objects.objects == {}
    assert store.delete(dataset_id) is False


def test_training_metadata_store_lists_model_metadata_without_loading_artifact_objects():
    database = MetadataDatabase("sqlite+pysqlite:///:memory:")
    objects = MemoryObjectStore()
    store = TrainingMetadataStore(database, objects)
    dataset_id = uuid4()
    model_version = "rec-test"
    artifact = {
        "artifact_schema_version": 1,
        "model_version": model_version,
        "dataset_id": str(dataset_id),
        "computed_at": "2026-11-21T00:00:00Z",
        "order_count": 1,
        "co_purchase_neighbors": {},
        "content_neighbors": {},
    }
    store.save_artifact(model_version, artifact)
    objects.objects.clear()

    assert store.list_artifacts() == [{
        "model_version": model_version,
        "dataset_id": str(dataset_id),
        "computed_at": "2026-11-21T00:00:00Z",
        "artifact_schema_version": 1,
        "evaluation_status": "not_evaluated",
    }]
    assert Models(store).list() == [{
        "model_version": model_version,
        "dataset_id": str(dataset_id),
        "computed_at": "2026-11-21T00:00:00Z",
        "artifact_schema_version": 1,
        "evaluation_status": "not_evaluated",
    }]


def test_training_metadata_store_tracks_jobs_models_and_active_deployment():
    database = MetadataDatabase("sqlite+pysqlite:///:memory:")
    objects = MemoryObjectStore()
    store = TrainingMetadataStore(database, objects)
    dataset_id = uuid4()
    job_id = uuid4()
    model_version = "rec-test"

    store.save_job(
        job_id,
        {
            "job_id": str(job_id),
            "dataset_id": str(dataset_id),
            "status": "queued",
            "created_at": "2026-11-21T00:00:00Z",
            "completed_at": None,
            "model_version": None,
            "artifact_path": None,
            "evaluation_status": None,
            "evaluation": None,
            "error": None,
        },
    )
    claimed = store.claim_next_job()
    assert claimed["job_id"] == str(job_id)
    assert store.get_job(job_id)["status"] == "running"

    artifact = {
        "artifact_schema_version": 1,
        "model_version": model_version,
        "dataset_id": str(dataset_id),
        "computed_at": "2026-11-21T00:00:00Z",
        "order_count": 1,
        "co_purchase_neighbors": {},
        "content_neighbors": {},
    }
    artifact_path = store.save_artifact(model_version, artifact)
    assert artifact_path == f"models/{model_version}/artifact.json"
    assert store.get_artifact(model_version) == artifact

    store.save_active_deployment({
        "model_version": model_version,
        "previous_model_version": None,
        "activated_at": "2026-11-21T00:00:00Z",
    })
    assert store.get_active_deployment()["model_version"] == model_version

    assert store.delete_artifact(model_version) is True
    assert store.get_artifact(model_version) is None
    assert store.list_artifacts() == []
    assert artifact_path not in objects.objects
    assert store.delete_artifact(model_version) is False
