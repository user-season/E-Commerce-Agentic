"""Composition root for configured use cases and concrete adapters."""

from functools import lru_cache
from pathlib import Path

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
