"""Training calculations and use cases without an HTTP application."""

from uuid import uuid4

import pytest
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


class MemoryStores:
    def __init__(self, dataset=None):
        self.dataset = dataset
        self.jobs = {}

    def get(self, dataset_id):
        return self.dataset

    def get_job(self, job_id):
        return self.jobs.get(job_id)

    def save_job(self, job_id, document):
        self.jobs = {**self.jobs, job_id: document}

    def claim_next_job(self):
        return None

    def save_artifact(self, model_version, document):
        return f"models/{model_version}.json"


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
