import os
import threading
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.admin.models import DatasetExtractionJob


def _event(stage: str, status: str, message: str | None = None) -> dict:
    return {
        "stage": stage,
        "status": status,
        "at": datetime.now(UTC).isoformat(),
        **({"message": message} if message else {}),
    }


def dataset_root() -> Path:
    return Path(os.getenv("RECOMMENDER_DATASET_DIR", "data/datasets")).resolve()


def create_extraction_job(db: Session, requested_by: UUID, lookback_days: int) -> DatasetExtractionJob:
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        db.execute(text("LOCK TABLE dataset_extraction_jobs IN SHARE ROW EXCLUSIVE MODE"))
    active = db.scalar(
        select(DatasetExtractionJob.id)
        .where(DatasetExtractionJob.status.in_(("queued", "running")))
        .limit(1)
    )
    if active is not None:
        db.rollback()
        raise RuntimeError("A dataset extraction is already queued or running")
    job_id = uuid4()
    row = DatasetExtractionJob(
        id=job_id,
        requested_by=requested_by,
        dataset_id=f"snapshot-{job_id.hex}",
        lookback_days=lookback_days,
        status="queued",
        stage="queued",
        events=[_event("queued", "completed")],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def list_extraction_jobs(db: Session, page: int, page_size: int) -> list[DatasetExtractionJob]:
    return list(
        db.scalars(
            select(DatasetExtractionJob)
            .order_by(DatasetExtractionJob.created_at.desc(), DatasetExtractionJob.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )


def get_extraction_job(db: Session, job_id: UUID) -> DatasetExtractionJob | None:
    return db.get(DatasetExtractionJob, job_id)


def claim_next_extraction(db: Session) -> DatasetExtractionJob | None:
    statement = (
        select(DatasetExtractionJob)
        .where(DatasetExtractionJob.status == "queued")
        .order_by(DatasetExtractionJob.created_at, DatasetExtractionJob.id)
        .limit(1)
    )
    dialect = db.bind.dialect.name if db.bind is not None else None
    if dialect == "postgresql":
        statement = statement.with_for_update(skip_locked=True)
        row = db.scalar(statement)
        if row is None:
            db.rollback()
            return None
        _mark_extraction_running(row)
        db.commit()
        db.refresh(row)
        return row

    candidate_id = db.scalar(statement.with_only_columns(DatasetExtractionJob.id))
    if candidate_id is None:
        db.rollback()
        return None
    now = datetime.now(UTC)
    claimed = db.execute(
        update(DatasetExtractionJob)
        .where(
            DatasetExtractionJob.id == candidate_id,
            DatasetExtractionJob.status == "queued",
        )
        .values(
            status="running",
            stage="extract_dataset",
            started_at=now,
            heartbeat_at=now,
        )
    )
    if claimed.rowcount != 1:
        db.rollback()
        return None
    db.commit()
    row = db.get(DatasetExtractionJob, candidate_id)
    if row is not None:
        db.refresh(row)
        row.events = [*row.events, _event("extract_dataset", "running")]
        db.commit()
    return row


def _mark_extraction_running(row: DatasetExtractionJob) -> None:
    now = datetime.now(UTC)
    row.status = "running"
    row.stage = "extract_dataset"
    row.started_at = now
    row.heartbeat_at = now
    row.events = [*row.events, _event("extract_dataset", "running")]


def fail_extraction(
    db: Session,
    job_id: UUID,
    message: str,
    stale_before: datetime | None = None,
) -> bool:
    row = db.scalar(
        select(DatasetExtractionJob)
        .where(DatasetExtractionJob.id == job_id)
        .with_for_update()
    )
    if row is None or row.status != "running":
        return False
    if stale_before is not None:
        heartbeat_at = row.heartbeat_at or row.started_at
        if heartbeat_at is None:
            return False
        if heartbeat_at.tzinfo is None:
            heartbeat_at = heartbeat_at.replace(tzinfo=UTC)
        if heartbeat_at >= stale_before:
            return False
    now = datetime.now(UTC)
    row.status = "failed"
    row.stage = "failed"
    row.error = message[:2000]
    row.heartbeat_at = now
    row.finished_at = now
    row.events = [*row.events, _event("failed", "failed", row.error)]
    db.commit()
    return True


def _write_snapshot(dataset, snapshot_path: Path) -> None:
    from recommender.infrastructure.datasets import save_dataset

    temporary_path = snapshot_path.with_name(f".{snapshot_path.name}.{uuid4().hex}.tmp")
    try:
        save_dataset(dataset, temporary_path)
        # Hard-link publication is atomic and fails rather than replacing a snapshot.
        os.link(temporary_path, snapshot_path)
    finally:
        temporary_path.unlink(missing_ok=True)


def run_extraction(
    db_factory,
    row: DatasetExtractionJob,
    source_database_url: str,
    heartbeat_interval_seconds: float = 30,
) -> None:
    job_id = row.id
    dataset_id = row.dataset_id
    root = dataset_root()
    snapshot_path = root / dataset_id / "snapshot.json"
    stop_heartbeat = threading.Event()
    heartbeat_thread = None
    heartbeat_failed = threading.Event()
    snapshot_published = False
    extraction_succeeded = False

    def heartbeat() -> None:
        while not stop_heartbeat.wait(heartbeat_interval_seconds):
            try:
                with db_factory() as db:
                    job = db.scalar(
                        select(DatasetExtractionJob)
                        .where(DatasetExtractionJob.id == job_id)
                        .with_for_update()
                    )
                    if job is None or job.status != "running":
                        return
                    job.heartbeat_at = datetime.now(UTC)
                    db.commit()
            except Exception:
                heartbeat_failed.set()
                stop_heartbeat.set()
                return

    try:
        from recommender.infrastructure.postgres import extract_dataset

        snapshot_path.parent.mkdir(parents=True, exist_ok=True)
        heartbeat_thread = threading.Thread(target=heartbeat, daemon=True)
        heartbeat_thread.start()
        dataset = extract_dataset(source_database_url, lookback_days=row.lookback_days)
        if heartbeat_failed.is_set():
            raise RuntimeError("Dataset extraction heartbeat could not be persisted")
        with db_factory() as db:
            job = db.scalar(
                select(DatasetExtractionJob)
                .where(DatasetExtractionJob.id == job_id)
                .with_for_update()
            )
            if job is None or job.status != "running":
                return
            if heartbeat_failed.is_set():
                raise RuntimeError("Dataset extraction heartbeat could not be persisted")
            job.stage = "save_snapshot"
            job.heartbeat_at = datetime.now(UTC)
            job.events = [*job.events, _event("save_snapshot", "running")]
            db.commit()

        with db_factory() as db:
            job = db.scalar(
                select(DatasetExtractionJob)
                .where(DatasetExtractionJob.id == job_id)
                .with_for_update()
            )
            if job is None or job.status != "running":
                return
            if heartbeat_failed.is_set():
                raise RuntimeError("Dataset extraction heartbeat could not be persisted")
            _write_snapshot(dataset, snapshot_path)
            snapshot_published = True
            result = {
                "captured_at": dataset.captured_at.isoformat(),
                "product_count": len(dataset.products),
                "interaction_count": len(dataset.interactions),
                "snapshot_file": "snapshot.json",
            }
            now = datetime.now(UTC)
            job.status = "succeeded"
            job.stage = "completed"
            job.result = result
            job.heartbeat_at = now
            job.finished_at = now
            job.events = [*job.events, _event("completed", "completed")]
            db.commit()
        extraction_succeeded = True
    except Exception as exc:
        # Driver errors may include partial credentials or server details.
        logger_message = f"Dataset extraction failed ({type(exc).__name__})"
        with db_factory() as db:
            fail_extraction(db, job_id, logger_message)
        if snapshot_published:
            snapshot_path.unlink(missing_ok=True)
    finally:
        if snapshot_published and not extraction_succeeded:
            snapshot_path.unlink(missing_ok=True)
        stop_heartbeat.set()
        if heartbeat_thread is not None:
            heartbeat_thread.join(timeout=heartbeat_interval_seconds + 1)
        try:
            snapshot_path.parent.rmdir()
        except OSError:
            pass


def source_database_url() -> str | None:
    return get_settings().RECOMMENDER_DATABASE_URL
