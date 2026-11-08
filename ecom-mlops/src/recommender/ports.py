"""Application-facing persistence and tracking interfaces (dependency inversion)."""

from pathlib import Path
from typing import Protocol

from recommender.domain import RankingModel


class ModelRepository(Protocol):
    def save(self, model: RankingModel, metadata: dict) -> Path: ...

    def load(self, version: str | None = None) -> RankingModel: ...

    def get_metadata(self, version: str) -> dict: ...

    def promote(self, version: str) -> None: ...


class ExperimentTracker(Protocol):
    def __call__(self, directory: Path, metadata: dict) -> str: ...
