import os
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.modules.admin.models import TrainingJob


def validate_dataset_path(dataset_id: str, dataset_root: Path) -> Path:
    if not dataset_id or Path(dataset_id).name != dataset_id or dataset_id in {".", ".."}:
        raise ValueError("Invalid dataset ID")
    root = dataset_root.resolve()
    candidate = (root / dataset_id / "snapshot.json").resolve()
    if root not in candidate.parents or not candidate.is_file():
        raise FileNotFoundError("Dataset snapshot not found")
    return candidate


def _event(stage: str, status: str, message: str | None = None) -> dict:
    return {
        "stage": stage,
        "status": status,
        "at": datetime.now(UTC).isoformat(),
        **({"message": message} if message else {}),
    }


def create_training_job(
    db: Session,
    requested_by: UUID,
    dataset_id: str,
    max_features: int,
    k: int,
) -> TrainingJob:
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        db.execute(text("LOCK TABLE training_jobs IN SHARE ROW EXCLUSIVE MODE"))
    active = db.scalar(
        select(TrainingJob.id).where(TrainingJob.status.in_(("queued", "running"))).limit(1)
    )
    if active is not None:
        db.rollback()
        raise RuntimeError("A training job is already queued or running")
    row = TrainingJob(
        requested_by=requested_by,
        dataset_id=dataset_id,
        max_features=max_features,
        k=k,
        status="queued",
        stage="queued",
        events=[_event("queued", "completed")],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def claim_next_job(db: Session, worker_id: str) -> TrainingJob | None:
    statement = (
        select(TrainingJob)
        .where(TrainingJob.status == "queued")
        .order_by(TrainingJob.created_at, TrainingJob.id)
        .limit(1)
    )
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        statement = statement.with_for_update(skip_locked=True)
    elif db.bind is not None and db.bind.dialect.name == "sqlite":
        statement = statement.with_for_update()
    row = db.scalar(statement)
    if row is None:
        db.rollback()
        return None
    now = datetime.now(UTC)
    row.status = "running"
    row.stage = "validate_dataset"
    row.worker_id = worker_id
    row.started_at = now
    row.heartbeat_at = now
    row.events = [*row.events, _event("validate_dataset", "running")]
    db.commit()
    db.refresh(row)
    return row


def record_job_event(
    db: Session,
    job_id: UUID,
    stage: str,
    status: str,
    *,
    message: str | None = None,
    result: dict | None = None,
) -> None:
    row = db.get(TrainingJob, job_id)
    if row is None or row.status != "running":
        return
    row.stage = stage
    row.heartbeat_at = datetime.now(UTC)
    if status == "completed":
        event = _event(stage, status)
    else:
        event = _event(stage, status, message)
    row.events = [*row.events, event]
    if result is not None:
        row.result = result
    db.commit()


def complete_job(db: Session, job_id: UUID, result: dict) -> None:
    row = db.get(TrainingJob, job_id)
    if row is None or row.status != "running":
        return
    now = datetime.now(UTC)
    row.status = "succeeded"
    row.stage = "completed"
    row.result = result
    row.heartbeat_at = now
    row.finished_at = now
    row.events = [*row.events, _event("completed", "completed")]
    db.commit()


def fail_job(db: Session, job_id: UUID, message: str) -> None:
    row = db.get(TrainingJob, job_id)
    if row is None or row.status != "running":
        return
    now = datetime.now(UTC)
    row.status = "failed"
    row.stage = "failed"
    row.error = message[:2000]
    row.heartbeat_at = now
    row.finished_at = now
    row.events = [*row.events, _event("failed", "failed", row.error)]
    db.commit()


def get_training_job(db: Session, job_id: UUID) -> TrainingJob | None:
    return db.get(TrainingJob, job_id)


def list_training_jobs(db: Session, page: int, page_size: int) -> list[TrainingJob]:
    return list(
        db.scalars(
            select(TrainingJob)
            .order_by(TrainingJob.created_at.desc(), TrainingJob.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )


def dataset_root_from_env() -> str:
    return str(Path(os.getenv("RECOMMENDER_DATASET_DIR", "data/datasets")).resolve())
