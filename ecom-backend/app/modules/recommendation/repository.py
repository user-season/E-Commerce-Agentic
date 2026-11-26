"""Persistence operations for backend-side recommendation orchestration jobs."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.recommendation.models import DatasetExtractionJob, TrainingJob


def get_extraction_job(db: Session, job_id: UUID) -> DatasetExtractionJob | None:
    return db.get(DatasetExtractionJob, job_id)


def delete_extraction_job(db: Session, job: DatasetExtractionJob) -> None:
    db.delete(job)
    db.commit()


def get_training_job(db: Session, job_id: UUID) -> TrainingJob | None:
    return db.get(TrainingJob, job_id)


def active_training_jobs_for_dataset(db: Session, dataset_id: str):
    return db.scalars(
        select(TrainingJob).where(
            TrainingJob.dataset_id == dataset_id,
            TrainingJob.status.in_(("queued", "running")),
        )
    ).all()


def extraction_jobs_for_user(db: Session, user_id: UUID, *, limit: int = 50):
    return db.scalars(
        select(DatasetExtractionJob)
        .where(DatasetExtractionJob.requested_by == user_id)
        .order_by(DatasetExtractionJob.created_at.desc(), DatasetExtractionJob.id.desc())
        .limit(limit)
    ).all()


def training_jobs_for_user(db: Session, user_id: UUID, *, limit: int = 50):
    return db.scalars(
        select(TrainingJob)
        .where(TrainingJob.requested_by == user_id)
        .order_by(TrainingJob.created_at.desc(), TrainingJob.id.desc())
        .limit(limit)
    ).all()
