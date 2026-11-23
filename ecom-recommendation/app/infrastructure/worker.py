"""Durable Recommendation training worker for the metadata database queue."""

from __future__ import annotations

import time
from uuid import UUID

from app.application.datasets import Datasets
from app.application.training import TrainingJobs
from app.bootstrap import _stores
from app.infrastructure import trainer


def run_once() -> bool:
    datasets, repository = _stores()
    job = repository.claim_next_job()
    if job is None:
        return False
    loader = Datasets(datasets).get
    TrainingJobs(
        datasets, repository, trainer.build_recommendation_artifact, dataset_loader=loader,
    ).execute(
        job_id=UUID(job["job_id"]),
        dataset_id=UUID(job["dataset_id"]),
    )
    return True


def main() -> None:
    while True:
        if not run_once():
            time.sleep(2)


if __name__ == "__main__":
    main()
