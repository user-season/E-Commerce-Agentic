"""Dependency providers connecting HTTP handlers to application use cases."""

from app.application.datasets import Datasets
from app.application.models import Models
from app.application.training import TrainingJobs
from app.bootstrap import build_datasets, build_models, build_training_jobs


def get_datasets() -> Datasets:
    return build_datasets()


def get_training_jobs() -> TrainingJobs:
    return build_training_jobs()


def get_models() -> Models:
    return build_models()
