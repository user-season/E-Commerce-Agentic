"""Boundaries consumed by MLOps application use cases."""

from collections.abc import Callable
from typing import Any, Protocol
from uuid import UUID

Document = dict[str, Any]
Trainer = Callable[[Document, UUID], tuple[Document, str]]


class DatasetRepository(Protocol):
    def save(self, dataset_id: UUID, document: Document) -> None: ...

    def get(self, dataset_id: UUID) -> Document | None: ...


class TrainingRepository(Protocol):
    def save_job(self, job_id: UUID, document: Document) -> None: ...

    def get_job(self, job_id: UUID) -> Document | None: ...

    def save_artifact(self, model_version: str, document: Document) -> str: ...

    def get_artifact(self, model_version: str) -> Document | None: ...

    def list_artifacts(self) -> list[Document]: ...

    def save_active_deployment(self, document: Document) -> None: ...

    def get_active_deployment(self) -> Document | None: ...


class ScheduleTraining(Protocol):
    def __call__(self, task: Callable[[UUID, UUID], None], job_id: UUID, dataset_id: UUID) -> None: ...
