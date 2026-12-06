"""Application services for dataset export and remote Recommendation job tracking."""

import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.modules.recommendation.client import RecommendationClient, RecommendationServiceError
from app.modules.recommendation.models import DatasetExtractionJob, TrainingJob
from app.modules.recommendation.parquet_export import iter_parquet_batches
from app.modules.recommendation.source_repository import (
    catalog_rows_page,
    count_catalog_rows,
    count_delivered_rows,
    purchase_rows_page,
)


def _upload_pages(
    *,
    kind: str,
    fetch_page: Callable[[Any], list[dict[str, Any]]],
    initial_cursor: Any,
    next_cursor: Callable[[list[dict[str, Any]]], Any],
    client: RecommendationClient,
    dataset_id: str,
    page_size: int,
) -> None:
    cursor = initial_cursor
    batch_index = 0
    while True:
        page = fetch_page(cursor)
        if not page:
            return
        for payload in iter_parquet_batches(kind, page):
            client.upload_dataset_batch(dataset_id, kind, batch_index, payload)
            batch_index += 1
        cursor = next_cursor(page)
        if len(page) < page_size:
            return


def _upload_dataset_snapshot(
    db: Session,
    *,
    lookback_days: int,
    client: RecommendationClient,
) -> dict[str, Any]:
    settings = get_settings()
    cutoff = datetime.now(UTC) - timedelta(days=lookback_days)
    snapshot_at = datetime.now(UTC)
    purchase_count = count_delivered_rows(db, cutoff)
    catalog_count = count_catalog_rows(db)
    if purchase_count == 0:
        raise ValueError("No delivered purchase rows were found in the selected range")
    if purchase_count > settings.RECOMMENDATION_MAX_PURCHASE_ROWS:
        raise ValueError("Delivered purchase rows exceed the configured Recommendation export limit")
    if catalog_count == 0:
        raise ValueError("No catalog rows are available for the dataset")
    if catalog_count > settings.RECOMMENDATION_MAX_CATALOG_ROWS:
        raise ValueError("Catalog rows exceed the configured Recommendation export limit")

    metadata = {
        "source": "commerce_backend_export",
        "snapshot_at": _iso(snapshot_at),
        "source_range": {"start": _iso(cutoff), "end": _iso(snapshot_at)},
        "purchase_row_count": purchase_count,
        "catalog_row_count": catalog_count,
    }
    staged = client.stage_dataset(metadata)
    dataset_id = staged["dataset_id"]

    def fetch_purchases(cursor: tuple[datetime, UUID, UUID] | None) -> list[dict[str, Any]]:
        return purchase_rows_page(
            db, cutoff=cutoff, after=cursor, page_size=settings.RECOMMENDATION_EXPORT_PAGE_SIZE,
        )

    def next_purchase_cursor(page: list[dict[str, Any]]) -> tuple[datetime, UUID, UUID]:
        last = page[-1]
        return (
            datetime.fromisoformat(last["purchased_at"]), UUID(last["order_id"]), last["line_id"],
        )

    def fetch_catalog(cursor: UUID | None) -> list[dict[str, Any]]:
        return catalog_rows_page(
            db, after_product_id=cursor, page_size=settings.RECOMMENDATION_EXPORT_PAGE_SIZE,
        )

    _upload_pages(
        kind="purchases",
        fetch_page=fetch_purchases,
        initial_cursor=None,
        next_cursor=next_purchase_cursor,
        client=client,
        dataset_id=dataset_id,
        page_size=settings.RECOMMENDATION_EXPORT_PAGE_SIZE,
    )
    _upload_pages(
        kind="catalog",
        fetch_page=fetch_catalog,
        initial_cursor=None,
        next_cursor=lambda page: UUID(page[-1]["product_id"]),
        client=client,
        dataset_id=dataset_id,
        page_size=settings.RECOMMENDATION_EXPORT_PAGE_SIZE,
    )
    return client.finalize_dataset(dataset_id)


def extract_dataset(db: Session, *, lookback_days: int) -> dict[str, Any]:
    settings = get_settings()
    cutoff = datetime.now(UTC) - timedelta(days=lookback_days)
    snapshot_at = datetime.now(UTC)
    purchase_count = count_delivered_rows(db, cutoff)
    if purchase_count == 0:
        raise ValueError("No delivered purchase rows were found in the selected range")
    if purchase_count > settings.RECOMMENDATION_MAX_PURCHASE_ROWS:
        raise ValueError("Delivered purchase rows exceed the configured Recommendation export limit")

    purchases = []
    cursor = None
    while True:
        page = purchase_rows_page(
            db, cutoff=cutoff, after=cursor, page_size=settings.RECOMMENDATION_EXPORT_PAGE_SIZE,
        )
        if not page:
            break
        purchases.extend({key: value for key, value in row.items() if key != "line_id"} for row in page)
        last = page[-1]
        cursor = (
            datetime.fromisoformat(last["purchased_at"]),
            UUID(last["order_id"]),
            last["line_id"],
        )
        if len(page) < settings.RECOMMENDATION_EXPORT_PAGE_SIZE:
            break

    catalog = []
    after_product_id = None
    while True:
        page = catalog_rows_page(
            db, after_product_id=after_product_id, page_size=settings.RECOMMENDATION_EXPORT_PAGE_SIZE,
        )
        if not page:
            break
        catalog.extend(page)
        after_product_id = UUID(page[-1]["product_id"])
        if len(catalog) > settings.RECOMMENDATION_MAX_CATALOG_ROWS:
            raise ValueError("Catalog rows exceed the configured Recommendation export limit")
        if len(page) < settings.RECOMMENDATION_EXPORT_PAGE_SIZE:
            break

    if not catalog:
        raise ValueError("No catalog rows are available for the dataset")
    catalog_ids = {row["product_id"] for row in catalog}
    missing = {row["product_id"] for row in purchases} - catalog_ids
    if missing:
        raise ValueError("Some delivered purchase rows have no catalog product mapping")

    snapshot = {
        "source": "commerce_backend_export",
        "snapshot_at": _iso(snapshot_at),
        "source_range": {"start": _iso(cutoff), "end": _iso(snapshot_at)},
        "purchase_rows": purchases,
        "catalog_rows": catalog,
    }
    payload_bytes = len(json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    if payload_bytes > settings.RECOMMENDATION_MAX_PAYLOAD_BYTES:
        raise ValueError("Snapshot payload exceeds the configured Recommendation request-size limit")
    return snapshot


def run_extraction_job(job_id: UUID) -> None:
    with SessionLocal() as db:
        job = db.get(DatasetExtractionJob, job_id)
        if job is None or job.status != "queued":
            return
        job.status = "running"
        job.stage = "exporting"
        job.started_at = datetime.now(UTC)
        job.heartbeat_at = datetime.now(UTC)
        _append_event(job, "exporting", "Preparing delivered purchase and catalog snapshot")
        db.commit()
        lookback_days = job.lookback_days

    try:
        with SessionLocal() as db:
            job = db.get(DatasetExtractionJob, job_id)
            if job is None:
                return
            job.stage = "uploading"
            job.heartbeat_at = datetime.now(UTC)
            _append_event(job, "uploading", "Uploading Parquet batches to Recommendation")
            db.commit()
            result = _upload_dataset_snapshot(
                db, lookback_days=lookback_days, client=RecommendationClient(),
            )
        with SessionLocal() as db:
            job = db.get(DatasetExtractionJob, job_id)
            if job is None:
                return
            job.dataset_id = result["dataset_id"]
            job.status = "succeeded"
            job.stage = "completed"
            job.result = {"dataset_id": result["dataset_id"], "metadata": result.get("metadata", {})}
            job.error = None
            job.heartbeat_at = datetime.now(UTC)
            job.finished_at = datetime.now(UTC)
            _append_event(job, "completed", "Dataset uploaded successfully")
            db.commit()
    except (RecommendationServiceError, OSError, ValueError, RuntimeError) as exc:
        _fail_extraction_job(job_id, str(exc))


def run_training_job(job_id: UUID) -> None:
    with SessionLocal() as db:
        job = db.get(TrainingJob, job_id)
        if job is None or job.status != "queued":
            return
        dataset_id = job.dataset_id
        job.status = "running"
        job.stage = "submitting"
        job.started_at = datetime.now(UTC)
        job.heartbeat_at = datetime.now(UTC)
        _append_event(job, "submitting", "Submitting training request to Recommendation")
        db.commit()

    try:
        remote = RecommendationClient().create_training_job(dataset_id)
        remote_id = remote["job_id"]
        with SessionLocal() as db:
            job = db.get(TrainingJob, job_id)
            if job is None:
                return
            job.worker_id = remote_id
            job.stage = "polling"
            job.heartbeat_at = datetime.now(UTC)
            _append_event(job, "polling", "Recommendation accepted training job")
            db.commit()

    except (RecommendationServiceError, OSError, ValueError, RuntimeError) as exc:
        _fail_training_job(job_id, str(exc))


def sync_training_job(db: Session, job: TrainingJob) -> TrainingJob:
    if job.status in {"succeeded", "failed"} or not job.worker_id:
        return job
    remote_id = job.worker_id
    try:
        result = RecommendationClient().get_training_job(remote_id)
    except RecommendationServiceError as exc:
        job.error = str(exc)[:2000]
        job.heartbeat_at = datetime.now(UTC)
        _append_event(job, "polling", str(exc)[:500])
        db.commit()
        return job

    remote_status = result["status"]
    job.heartbeat_at = datetime.now(UTC)
    job.result = _training_result(remote_id, result)
    if remote_status == "succeeded":
        job.status = "succeeded"
        job.stage = "completed"
        job.error = None
        job.finished_at = datetime.now(UTC)
        _append_event(job, "completed", "Recommendation training completed")
    elif remote_status == "failed":
        job.status = "failed"
        job.stage = "failed"
        job.error = _safe_remote_error(result.get("error"))
        job.finished_at = datetime.now(UTC)
        _append_event(job, "failed", "Recommendation training failed")
    else:
        job.error = None
        last_stage = job.events[-1].get("stage") if job.events else None
        job.stage = remote_status
        if last_stage != remote_status:
            _append_event(job, remote_status, "Training is still in progress")
    db.commit()
    return job


def refresh_training_job(job_id: UUID) -> None:
    with SessionLocal() as db:
        job = db.get(TrainingJob, job_id)
        if job is None:
            return
        sync_training_job(db, job)


def _fail_extraction_job(job_id: UUID, message: str) -> None:
    with SessionLocal() as db:
        job = db.get(DatasetExtractionJob, job_id)
        if job is None:
            return
        job.status = "failed"
        job.stage = "failed"
        job.error = message[:2000]
        job.finished_at = datetime.now(UTC)
        job.heartbeat_at = job.finished_at
        _append_event(job, "failed", message[:500])
        db.commit()


def _fail_training_job(job_id: UUID, message: str) -> None:
    with SessionLocal() as db:
        job = db.get(TrainingJob, job_id)
        if job is None:
            return
        job.status = "failed"
        job.stage = "failed"
        job.error = message[:2000]
        job.finished_at = datetime.now(UTC)
        job.heartbeat_at = job.finished_at
        _append_event(job, "failed", message[:500])
        db.commit()


def _append_event(job: DatasetExtractionJob | TrainingJob, stage: str, message: str) -> None:
    events = list(job.events or [])
    events.append({
        "at": _iso(datetime.now(UTC)),
        "stage": stage,
        "status": job.status,
        "message": message,
    })
    job.events = events[-100:]


def _training_result(remote_job_id: str, result: dict[str, Any]) -> dict[str, Any]:
    return {
        "remote_job_id": remote_job_id,
        "model_version": result.get("model_version"),
        "artifact_path": result.get("artifact_path"),
        "remote_status": result.get("status"),
        "evaluation_status": result.get("evaluation_status"),
        "evaluation": result.get("evaluation"),
    }


def _safe_remote_error(error: Any) -> str:
    if not isinstance(error, str) or not error.strip():
        return "Recommendation training failed"
    return error[:1800]


def _iso(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
