"""Composition root for configured use cases and concrete adapters."""

from app.application.datasets import Datasets
from app.application.models import Models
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


def _stores() -> tuple[object, object]:
    settings = Settings()
    if settings.storage_backend == "minio":
        if not settings.minio_access_key or settings.minio_secret_key is None:
            raise ValueError("MinIO credentials are required when STORAGE_BACKEND=minio")
        objects = MinioObjectStore(
            settings.minio_endpoint,
            settings.minio_access_key,
            settings.minio_secret_key.get_secret_value(),
            settings.minio_bucket,
            settings.minio_secure,
        )
        database = MetadataDatabase(settings.recommendation_database_url)
        return DatasetMetadataStore(database, objects), TrainingMetadataStore(database, objects)

    return DatasetStore(settings.artifact_dir), TrainingStore(settings.artifact_dir)


def build_datasets() -> Datasets:
    datasets, _ = _stores()
    return Datasets(datasets)


def build_training_jobs() -> TrainingJobs:
    datasets, training = _stores()
    loader = Datasets(datasets).get
    return TrainingJobs(datasets, training, trainer.build_recommendation_artifact, dataset_loader=loader)


def build_models() -> Models:
    _, training = _stores()
    return Models(training)
