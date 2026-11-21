"""Dependency providers connecting HTTP handlers to application use cases."""

from typing import Annotated

from fastapi import BackgroundTasks

from app.application.datasets import Datasets
from app.application.models import Models
from app.application.ports import ScheduleTraining
from app.application.training import TrainingJobs
from app.bootstrap import build_datasets, build_models, build_training_jobs
from app.core.config import Settings


def get_datasets() -> Datasets:
    return build_datasets()


def get_training_jobs() -> TrainingJobs:
    return build_training_jobs()


def get_training_scheduler(
    background_tasks: BackgroundTasks,
) -> ScheduleTraining | None:
    if Settings().training_execution == "background":
        return background_tasks.add_task
    return None


def get_models() -> Models:
    return build_models()
