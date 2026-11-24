"""Training job lifecycle, independent of HTTP and concrete ML libraries."""

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID, uuid4

from app.application.ports import (
    DatasetRepository,
    Document,
    ScheduleTraining,
    Trainer,
    TrainingRepository,
)
from app.domain.errors import DatasetNotFound, StorageUnavailable, TrainingJobNotFound


def _evaluation_details(artifact: Document) -> Document | None:
    fields = (
        "metrics", "baselines", "catalog_coverage", "split_boundary_at",
        "train_order_count", "test_order_count",
        "evaluated_interactions", "evaluated_users", "unevaluable_interactions",
        "catalog_snapshot_at", "k",
    )
    return {field: artifact[field] for field in fields if field in artifact} or None


class TrainingJobs:
    def __init__(
        self,
        datasets: DatasetRepository,
        jobs: TrainingRepository,
        trainer: Trainer,
        dataset_loader: Callable[[UUID], Document] | None = None,
    ):
        self.datasets = datasets
        self.jobs = jobs
        self.trainer = trainer
        self.dataset_loader = dataset_loader or datasets.get

    def submit(self, dataset_id: UUID, schedule: ScheduleTraining | None = None) -> Document:
        if self.datasets.get(dataset_id) is None:
            raise DatasetNotFound(dataset_id)
        job_id = uuid4()
        job = {
            "job_id": str(job_id),
            "dataset_id": str(dataset_id),
            "status": "queued",
            "created_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "completed_at": None,
            "model_version": None,
            "artifact_path": None,
            "evaluation_status": None,
            "evaluation": None,
            "error": None,
        }
        try:
            self.jobs.save_job(job_id, job)
        except OSError as exc:
            raise StorageUnavailable from exc
        if schedule is not None:
            schedule(self.execute, job_id, dataset_id)
        return job

    def get(self, job_id: UUID) -> Document:
        job = self.jobs.get_job(job_id)
        if job is None:
            raise TrainingJobNotFound(job_id)
        return job

    def execute(self, job_id: UUID, dataset_id: UUID) -> None:
        job = self.jobs.get_job(job_id)
        if job is None:
            return
        try:
            dataset = self.dataset_loader(dataset_id)
            if dataset is None:
                raise ValueError("Dataset was not found while training was running.")
            artifact, model_version = self.trainer(dataset, dataset_id)
            artifact_path = self.jobs.save_artifact(model_version, artifact)
            completed = {
                **job, "status": "succeeded", "model_version": model_version,
                "artifact_path": artifact_path,
                "evaluation_status": artifact.get("evaluation_status", "not_evaluated"),
                "evaluation": _evaluation_details(artifact),
                "error": None,
            }
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
            completed = {**job, "status": "failed", "error": f"Training failed: {exc}"}
        self.jobs.save_job(job_id, {
            **completed,
            "completed_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        })
