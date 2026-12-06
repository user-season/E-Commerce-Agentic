"""Training calculations and use cases without an HTTP application."""

import hashlib
from uuid import UUID, uuid4

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from app.application.datasets import Datasets
from app.application.training import TrainingJobs
from app.domain.errors import DatasetNotFound, StorageUnavailable, TrainingJobNotFound
from app.infrastructure.co_purchase import compute_co_purchase
from app.infrastructure.content_similarity import compute_content_neighbors


def test_co_purchase_deduplicates_products_and_preserves_scores():
    order_count, neighbors = compute_co_purchase([
        {"order_id": "one", "product_id": "a"},
        {"order_id": "one", "product_id": "a"},
        {"order_id": "one", "product_id": "b"},
        {"order_id": "two", "product_id": "a"},
    ])
    assert order_count == 2
    assert neighbors["a"] == [{"product_id": "b", "pair_count": 1, "confidence": 0.5, "lift": 1.0}]
    assert neighbors["b"][0]["confidence"] == 1.0


def test_content_neighbors_exclude_self_and_preserve_backend_ids():
    rows = [{"product_id": value, "name": "cotton shirt"} for value in ("b", "a", "c")]
    neighbors = compute_content_neighbors(rows)
    assert [row["product_id"] for row in neighbors["b"]] == ["a", "c"]
    assert neighbors["b"][0]["similarity"] == pytest.approx(1.0)
    assert compute_content_neighbors([]) == {}


def test_content_neighbors_are_limited_to_requested_top_k():
    rows = [{"product_id": value, "name": "cotton shirt"} for value in ("d", "b", "a", "c")]

    neighbors = compute_content_neighbors(rows, max_neighbors=1)

    assert all(len(rows) <= 1 for rows in neighbors.values())
    assert [row["product_id"] for row in neighbors["b"]] == ["a"]


def test_content_neighbors_reject_negative_neighbor_limit():
    with pytest.raises(ValueError, match="max_neighbors must be non-negative"):
        compute_content_neighbors([], max_neighbors=-1)


def test_content_neighbors_handle_catalog_without_text():
    rows = [{"product_id": value, "name": "", "description": ""} for value in ("a", "b")]

    assert compute_content_neighbors(rows) == {"a": [], "b": []}


def test_co_purchase_neighbors_are_limited_to_requested_top_k():
    _, neighbors = compute_co_purchase([
        {"order_id": "one", "product_id": product_id}
        for product_id in ("a", "b", "c", "d")
    ], max_neighbors=1)

    assert all(len(rows) <= 1 for rows in neighbors.values())
    assert neighbors["a"][0]["product_id"] == "b"


def test_co_purchase_rejects_invalid_neighbor_and_basket_limits():
    with pytest.raises(ValueError, match="max_neighbors must be non-negative"):
        compute_co_purchase([], max_neighbors=-1)
    with pytest.raises(ValueError, match="max_basket_size must be positive"):
        compute_co_purchase([], max_basket_size=0)
    with pytest.raises(ValueError, match="min_pair_count must be positive"):
        compute_co_purchase([], min_pair_count=0)


def test_co_purchase_filters_pairs_below_min_pair_count():
    order_count, neighbors = compute_co_purchase([
        {"order_id": "o1", "product_id": "a"},
        {"order_id": "o1", "product_id": "b"},
        {"order_id": "o2", "product_id": "a"},
        {"order_id": "o2", "product_id": "b"},
        {"order_id": "o3", "product_id": "a"},
        {"order_id": "o3", "product_id": "c"},
    ], min_pair_count=2)

    assert order_count == 3
    assert [row["product_id"] for row in neighbors["a"]] == ["b"]
    assert "c" not in neighbors


def test_co_purchase_rejects_oversized_basket_instead_of_silently_truncating():
    purchases = [
        {"order_id": "one", "product_id": product_id}
        for product_id in ("a", "b", "c")
    ]

    with pytest.raises(ValueError, match="basket exceeds maximum size"):
        compute_co_purchase(purchases, max_basket_size=2)


class MemoryStores:
    def __init__(self, dataset=None):
        self.dataset = dataset
        self.jobs = {}

    def get(self, dataset_id):
        return self.dataset

    def get_staged(self, dataset_id):
        return None

    def list_batches(self, dataset_id, kind):
        return []

    def get_batch(self, dataset_id, kind, index):
        return None

    def get_job(self, job_id):
        return self.jobs.get(job_id)

    def save_job(self, job_id, document):
        self.jobs = {**self.jobs, job_id: document}

    def claim_next_job(self):
        return None

    def save_artifact(self, model_version, document):
        return f"models/{model_version}.json"


class ManifestStores(MemoryStores):
    def __init__(self, dataset, batches):
        super().__init__(dataset)
        self.batches = batches

    def get_batch(self, dataset_id, kind, index):
        return self.batches.get((kind, index))


def test_training_use_case_materializes_manifest_batches_before_trainer():
    dataset_id = uuid4()
    purchase_row = {
        "order_id": "10000000-0000-0000-0000-000000000001",
        "user_id": "40000000-0000-0000-0000-000000000001",
        "product_id": "20000000-0000-0000-0000-000000000001",
        "purchased_at": "2026-11-12T12:00:00Z",
        "quantity": 1,
    }
    sink = pa.BufferOutputStream()
    schema = pa.schema([
        ("order_id", pa.string()), ("user_id", pa.string()), ("product_id", pa.string()),
        ("purchased_at", pa.string()), ("quantity", pa.int64()),
    ])
    pq.write_table(pa.Table.from_pylist([purchase_row], schema=schema), sink)
    batch_bytes = sink.getvalue().to_pybytes()
    dataset = {
        "dataset_id": str(dataset_id),
        "status": "ready",
        "manifest": {
            "batches": [{
                "kind": "purchases", "batch_index": 0,
                "sha256": hashlib.sha256(batch_bytes).hexdigest(),
            }],
        },
    }
    stores = ManifestStores(dataset, {("purchases", 0): batch_bytes})
    captured = []
    use_case = TrainingJobs(
        stores,
        stores,
        lambda document, _: (captured.append(document) or {}, "rec-test"),
        dataset_loader=Datasets(stores).get,
    )

    job = use_case.submit(dataset_id)
    use_case.execute(UUID(job["job_id"]), dataset_id)

    assert captured[0]["purchase_rows"][0]["product_id"] == purchase_row["product_id"]
    assert captured[0]["catalog_rows"] == []


def test_training_without_loader_keeps_existing_repository_contract():
    dataset = {"purchase_rows": [], "catalog_rows": []}
    stores = MemoryStores(dataset)
    use_case = TrainingJobs(stores, stores, lambda document, _: (document, "rec-test"))

    job = use_case.submit(uuid4())
    use_case.execute(UUID(job["job_id"]), UUID(job["dataset_id"]))

    assert use_case.get(UUID(job["job_id"]))["status"] == "succeeded"


def test_training_use_case_runs_with_fake_adapters_and_no_http():
    stores = MemoryStores({"purchase_rows": [], "catalog_rows": []})
    evaluation = {"evaluation_status": "evaluated", "metrics": {"recall_at_10": 0.5}}
    use_case = TrainingJobs(stores, stores, lambda dataset, dataset_id: ({**evaluation}, "rec-test"))
    tasks = []
    job = use_case.submit(uuid4(), lambda *task: tasks.append(task))
    assert job["status"] == "queued"
    task, job_id, dataset_id = tasks[0]
    task(job_id, dataset_id)
    completed = use_case.get(job_id)
    assert completed["status"] == "succeeded"
    assert completed["artifact_path"] == "models/rec-test.json"
    assert completed["evaluation_status"] == "evaluated"
    assert completed["evaluation"] == {"metrics": {"recall_at_10": 0.5}}
    assert job["status"] == "queued"  # Execution must not mutate the submission response.


def test_training_use_case_reports_missing_resources():
    stores = MemoryStores()
    use_case = TrainingJobs(stores, stores, lambda dataset, dataset_id: ({}, "unused"))
    with pytest.raises(DatasetNotFound):
        use_case.submit(uuid4(), lambda *task: None)
    with pytest.raises(TrainingJobNotFound):
        use_case.get(uuid4())
    use_case.execute(uuid4(), uuid4())


def test_training_submission_does_not_schedule_when_persistence_fails(monkeypatch):
    stores = MemoryStores({})
    use_case = TrainingJobs(stores, stores, lambda dataset, dataset_id: ({}, "unused"))
    tasks = []

    def fail_save(*args):
        raise OSError("storage unavailable")

    monkeypatch.setattr(stores, "save_job", fail_save)
    with pytest.raises(StorageUnavailable):
        use_case.submit(uuid4(), lambda *task: tasks.append(task))
    assert tasks == []
