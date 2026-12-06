"""Durable Recommendation training worker for the metadata database queue."""

from __future__ import annotations

import socket
import time
from uuid import UUID

from app.application.datasets import Datasets
from app.application.training import TrainingJobs
from app.bootstrap import _stores
from app.infrastructure import trainer

WORKER_ID = socket.gethostname() or "recommendation-worker"


def _heartbeat(repository: object, status: str, active_job_id: str | None = None) -> None:
    recorder = getattr(repository, "record_worker_heartbeat", None)
    if callable(recorder):
        recorder(WORKER_ID, status=status, active_job_id=active_job_id)


def run_once() -> bool:
    datasets, repository = _stores()
    _heartbeat(repository, status="idle")
    job = repository.claim_next_job()
    if job is None:
        return False
    _heartbeat(repository, status="running", active_job_id=job["job_id"])
    loader = Datasets(datasets).get
    try:
        TrainingJobs(
            datasets, repository, trainer.build_recommendation_artifact, dataset_loader=loader,
        ).execute(
            job_id=UUID(job["job_id"]),
            dataset_id=UUID(job["dataset_id"]),
        )
    finally:
        _heartbeat(repository, status="idle")
    return True


def main() -> None:
    while True:
        if not run_once():
            time.sleep(2)


if __name__ == "__main__":
    main()
