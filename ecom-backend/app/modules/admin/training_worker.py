import argparse
import logging
import os
import socket
import time
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.modules.admin.models import DatasetExtractionJob

from app.core.config import get_settings
from app.modules.admin.models import TrainingJob
from app.modules.admin.training_service import (
    claim_next_job,
    complete_job,
    fail_job,
    record_job_event,
    validate_dataset_path,
)
from app.modules.admin.dataset_extraction_service import (
    claim_next_extraction,
    run_extraction,
    source_database_url,
)

logger = logging.getLogger("admin.training_worker")


def mark_stale_jobs(db_factory, stale_after_seconds: int) -> int:
    from datetime import UTC, datetime, timedelta

    cutoff = datetime.now(UTC) - timedelta(seconds=stale_after_seconds)
    with db_factory() as db:
        rows = db.scalars(
            select(TrainingJob).where(
                TrainingJob.status == "running",
                TrainingJob.heartbeat_at < cutoff,
            )
        ).all()
        stale_ids = [row.id for row in rows]
    for job_id in stale_ids:
        with db_factory() as db:
            fail_job(db, job_id, "Training worker heartbeat expired")
    return len(stale_ids)


def mark_stale_extractions(db_factory, stale_after_seconds: int) -> int:
    from datetime import UTC, datetime, timedelta

    cutoff = datetime.now(UTC) - timedelta(seconds=stale_after_seconds)
    with db_factory() as db:
        rows = db.scalars(
            select(DatasetExtractionJob).where(
                DatasetExtractionJob.status == "running",
                (DatasetExtractionJob.heartbeat_at < cutoff)
                | (
                    DatasetExtractionJob.heartbeat_at.is_(None)
                    & (DatasetExtractionJob.started_at < cutoff)
                ),
            )
        ).all()
        stale_ids = [row.id for row in rows]
    from app.modules.admin.dataset_extraction_service import fail_extraction

    failed_count = 0
    for job_id in stale_ids:
        with db_factory() as db:
            failed_count += fail_extraction(
                db,
                job_id,
                "Dataset extraction worker heartbeat expired",
                stale_before=cutoff,
            )
    return failed_count


def run_job(db_factory, row: TrainingJob, artifact_dir: Path, tracking_uri: str | None) -> None:
    job_id = row.id
    try:
        dataset_root = Path(os.getenv("RECOMMENDER_DATASET_DIR", "data/datasets"))
        snapshot_path = validate_dataset_path(row.dataset_id, dataset_root)
        with db_factory() as db:
            record_job_event(db, job_id, "validate_dataset", "completed")

        from recommender.infrastructure.artifacts import ArtifactStore
        from recommender.infrastructure.datasets import load_dataset
        from recommender.pipeline import train

        dataset = load_dataset(snapshot_path)
        version = f"job-{job_id.hex}"
        tracker = None
        if tracking_uri:
            from functools import partial

            from recommender.infrastructure.tracking import track_training

            tracker = partial(track_training, tracking_uri)

        def progress(stage: str, state: str, detail: dict | str | None = None) -> None:
            with db_factory() as db:
                if isinstance(detail, dict) and stage == "evaluate" and state == "completed":
                    record_job_event(db, job_id, stage, state, result=detail["evaluation"])
                else:
                    record_job_event(db, job_id, stage, state, message=detail if isinstance(detail, str) else None)

        metadata = train(
            dataset,
            ArtifactStore(artifact_dir),
            version,
            max_features=row.max_features,
            k=row.k,
            tracker=tracker,
            progress=progress,
        )
        with db_factory() as db:
            complete_job(db, job_id, {"model_version": version, **metadata})
    except Exception as exc:
        logger.exception("Training job %s failed", job_id)
        with db_factory() as db:
            fail_job(db, job_id, f"{type(exc).__name__}: {exc}")


def run_worker(poll_seconds: float = 2.0, stale_after_seconds: int = 900) -> None:
    settings = get_settings()
    engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)
    db_factory = sessionmaker(bind=engine, expire_on_commit=False)
    worker_id = f"{socket.gethostname()}:{os.getpid()}"
    artifact_dir = Path(os.getenv("RECOMMENDER_ARTIFACT_DIR", "artifacts"))
    tracking_uri = os.getenv("MLFLOW_TRACKING_URI")
    try:
        while True:
            stale_count = mark_stale_jobs(db_factory, stale_after_seconds)
            stale_extraction_count = mark_stale_extractions(db_factory, stale_after_seconds)
            if stale_count:
                logger.warning("Marked %d stale training jobs failed", stale_count)
            if stale_extraction_count:
                logger.warning("Marked %d stale dataset extraction jobs failed", stale_extraction_count)
            with db_factory() as db:
                row = claim_next_job(db, worker_id)
            if row is not None:
                run_job(db_factory, row, artifact_dir, tracking_uri)
                continue

            with db_factory() as db:
                extraction = claim_next_extraction(db)
            if extraction is None:
                time.sleep(poll_seconds)
                continue
            configured_source_url = source_database_url()
            if configured_source_url is None:
                from app.modules.admin.dataset_extraction_service import fail_extraction

                with db_factory() as db:
                    fail_extraction(db, extraction.id, "Source database is not configured")
                continue
            run_extraction(db_factory, extraction, configured_source_url)
    finally:
        engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(prog="ecom-training-worker")
    parser.add_argument("--poll-seconds", type=float, default=2.0)
    parser.add_argument("--stale-after-seconds", type=int, default=900)
    args = parser.parse_args()
    if args.poll_seconds <= 0 or args.stale_after_seconds < 1:
        parser.error("poll seconds must be positive and stale timeout at least 1")
    run_worker(args.poll_seconds, args.stale_after_seconds)


if __name__ == "__main__":
    main()
