"""Composition root for configured use cases and concrete adapters."""

from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

from sqlalchemy.exc import SQLAlchemyError

from app.application.datasets import Datasets
from app.application.models import ArtifactCache, Models
from app.application.training import TrainingJobs
from app.core.config import Settings
from app.infrastructure import trainer
from app.infrastructure.dataset_store import DatasetStore
from app.infrastructure.metadata_db import MetadataDatabase
from app.infrastructure.metadata_stores import (
    DatasetMetadataStore,
    TrainingMetadataStore,
)
from app.infrastructure.object_store import MinioObjectStore
from app.infrastructure.training_store import TrainingStore

WORKER_HEARTBEAT_TTL_SECONDS = 30


@lru_cache(maxsize=8)
def _cached_local_bundle(resolved_root: str) -> tuple[DatasetStore, TrainingStore, ArtifactCache]:
    root = Path(resolved_root)
    return DatasetStore(root), TrainingStore(root), ArtifactCache()


@lru_cache(maxsize=4)
def _cached_minio_bundle(
    database_url: str,
    endpoint: str,
    access_key: str,
    secret_key: str,
    bucket: str,
    secure: bool,
) -> tuple[DatasetMetadataStore, TrainingMetadataStore, ArtifactCache]:
    objects = MinioObjectStore(endpoint, access_key, secret_key, bucket, secure)
    database = MetadataDatabase(database_url)
    return DatasetMetadataStore(database, objects), TrainingMetadataStore(database, objects), ArtifactCache()


def _store_bundle() -> tuple[object, object, ArtifactCache]:
    settings = Settings()
    if settings.storage_backend == "minio":
        if not settings.minio_access_key or settings.minio_secret_key is None:
            raise ValueError("MinIO credentials are required when STORAGE_BACKEND=minio")
        return _cached_minio_bundle(
            settings.recommendation_database_url,
            settings.minio_endpoint,
            settings.minio_access_key,
            settings.minio_secret_key.get_secret_value(),
            settings.minio_bucket,
            settings.minio_secure,
        )

    return _cached_local_bundle(str(settings.artifact_dir.resolve()))


def _stores() -> tuple[object, object]:
    datasets, training, _ = _store_bundle()
    return datasets, training


def clear_store_caches() -> None:
    _cached_local_bundle.cache_clear()
    _cached_minio_bundle.cache_clear()


def build_datasets() -> Datasets:
    datasets, _ = _stores()
    return Datasets(datasets)


def build_training_jobs() -> TrainingJobs:
    datasets, training = _stores()
    loader = Datasets(datasets).get
    return TrainingJobs(datasets, training, trainer.build_recommendation_artifact, dataset_loader=loader)


def build_models() -> Models:
    _, training, artifact_cache = _store_bundle()
    return Models(training, artifact_cache=artifact_cache)


def get_dependency_health() -> dict[str, Any]:
    settings = Settings()
    db_status = "active"
    db_latency_ms: float | None = 0.0
    worker_status = "active" if settings.training_execution == "background" else "unavailable"
    worker_last_seen: str | None = None

    if settings.storage_backend == "minio":
        try:
            _, training_store = _stores()
            ping = getattr(training_store, "ping_database", None)
            if callable(ping):
                db_latency_ms = float(ping())
                db_status = "active"
            else:
                db_status = "unavailable"
                db_latency_ms = None

            if settings.training_execution == "worker":
                get_hb = getattr(training_store, "get_latest_worker_heartbeat", None)
                heartbeat = get_hb() if callable(get_hb) else None
                if heartbeat and heartbeat.get("last_seen_at"):
                    worker_last_seen = str(heartbeat["last_seen_at"])
                    seen_at = datetime.fromisoformat(worker_last_seen)
                    if seen_at.tzinfo is None:
                        seen_at = seen_at.replace(tzinfo=UTC)
                    if datetime.now(UTC) - seen_at <= timedelta(seconds=WORKER_HEARTBEAT_TTL_SECONDS):
                        worker_status = "active"
        except (SQLAlchemyError, ValueError, OSError):
            db_status = "unavailable"
            db_latency_ms = None
            if settings.training_execution == "worker":
                worker_status = "unavailable"

    return {
        "database": {"status": db_status, "latency_ms": db_latency_ms},
        "worker": {"status": worker_status, "last_seen_at": worker_last_seen},
    }
