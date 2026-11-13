"""Composition root for configured use cases and concrete adapters."""

from app.application.datasets import Datasets
from app.application.models import Models
from app.application.training import TrainingJobs
from app.core.config import Settings
from app.infrastructure import trainer
from app.infrastructure.dataset_store import DatasetStore
from app.infrastructure.training_store import TrainingStore


def build_datasets() -> Datasets:
    return Datasets(DatasetStore(Settings().artifact_dir))


def build_training_jobs() -> TrainingJobs:
    root = Settings().artifact_dir
    return TrainingJobs(DatasetStore(root), TrainingStore(root), trainer.build_recommendation_artifact)


def build_models() -> Models:
    return Models(TrainingStore(Settings().artifact_dir))
