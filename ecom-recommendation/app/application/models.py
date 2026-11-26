"""Model registry, deployment selection, and recommendation use cases."""

from __future__ import annotations

import math
import threading
import time
from datetime import UTC, datetime
from uuid import UUID

from app.application.ports import Document, TrainingRepository
from app.application.ranking import rank_recommendations
from app.domain.errors import (
    ActiveModelDeletionForbidden,
    ActiveModelUnavailable,
    ModelArtifactInvalid,
    ModelNotFound,
    StorageUnavailable,
)

ARTIFACT_SCHEMA_VERSION = 1
DEFAULT_ARTIFACT_CACHE_TTL_SECONDS = 60.0


class ArtifactCache:
    """Thread-safe short-lived cache for the validated active recommendation artifact."""

    def __init__(self, ttl_seconds: float = DEFAULT_ARTIFACT_CACHE_TTL_SECONDS):
        self._ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self._version: str | None = None
        self._artifact: Document | None = None
        self._expires_at: float = 0.0

    def get(self, model_version: str) -> Document | None:
        with self._lock:
            if (
                self._version == model_version
                and self._artifact is not None
                and time.monotonic() < self._expires_at
            ):
                return self._artifact
            return None

    def set(self, model_version: str, artifact: Document) -> None:
        with self._lock:
            self._version = model_version
            self._artifact = artifact
            self._expires_at = time.monotonic() + self._ttl_seconds

    def invalidate(self, model_version: str | None = None) -> None:
        with self._lock:
            if model_version is None or self._version == model_version:
                self._version = None
                self._artifact = None
                self._expires_at = 0.0


class Models:
    def __init__(
        self,
        repository: TrainingRepository,
        *,
        artifact_cache: ArtifactCache | None = None,
    ):
        self.repository = repository
        self._artifact_cache = artifact_cache

    def list(self) -> list[Document]:
        summaries = []
        for artifact in self.repository.list_artifacts():
            try:
                if artifact.get("artifact_schema_version") != ARTIFACT_SCHEMA_VERSION:
                    continue
                if self._has_neighbor_graph(artifact):
                    self._validate(artifact, artifact["model_version"])
                summaries.append(self._summary_metadata(artifact))
            except (ModelArtifactInvalid, TypeError, ValueError, KeyError, AttributeError):
                continue
        return sorted(summaries, key=lambda row: str(row["model_version"]))

    def get(self, model_version: str) -> Document:
        _validate_model_version(model_version)
        artifact = self.repository.get_artifact(model_version)
        if artifact is None:
            raise ModelNotFound(model_version)
        self._validate(artifact, model_version)
        return self._summary(artifact)

    def activate(self, model_version: str) -> Document:
        _validate_model_version(model_version)
        artifact = self.repository.get_artifact(model_version)
        if artifact is None:
            raise ModelNotFound(model_version)
        self._validate(artifact, model_version)
        previous = self.repository.get_active_deployment()
        deployment = {
            "model_version": model_version,
            "previous_model_version": previous.get("model_version") if previous else None,
            "activated_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        }
        try:
            self.repository.save_active_deployment(deployment)
        except OSError as exc:
            raise StorageUnavailable from exc
        if self._artifact_cache is not None:
            self._artifact_cache.set(model_version, artifact)
        return deployment

    def delete(self, model_version: str) -> None:
        _validate_model_version(model_version)
        deployment = self.repository.get_active_deployment()
        if isinstance(deployment, dict) and deployment.get("model_version") == model_version:
            raise ActiveModelDeletionForbidden(model_version)
        try:
            deleted = self.repository.delete_artifact(model_version)
        except OSError as exc:
            raise StorageUnavailable from exc
        if not deleted:
            raise ModelNotFound(model_version)
        if self._artifact_cache is not None:
            self._artifact_cache.invalidate(model_version)
        if isinstance(deployment, dict) and deployment.get("previous_model_version") == model_version:
            updated_deployment = {**deployment, "previous_model_version": None}
            try:
                self.repository.save_active_deployment(updated_deployment)
            except OSError as exc:
                raise StorageUnavailable from exc

    def _load_active_artifact(self, *, use_cache: bool) -> tuple[Document, Document]:
        deployment = self.repository.get_active_deployment()
        if not isinstance(deployment, dict):
            raise ActiveModelUnavailable
        version = deployment.get("model_version")
        if not isinstance(version, str):
            raise ActiveModelUnavailable
        try:
            _validate_model_version(version)
        except ModelNotFound as exc:
            raise ActiveModelUnavailable from exc
        if use_cache and self._artifact_cache is not None:
            cached = self._artifact_cache.get(version)
            if cached is not None:
                return deployment, cached
        artifact = self.repository.get_artifact(version)
        if artifact is None:
            if self._artifact_cache is not None:
                self._artifact_cache.invalidate(version)
            raise ActiveModelUnavailable
        try:
            self._validate(artifact, version)
        except ModelArtifactInvalid as exc:
            if self._artifact_cache is not None:
                self._artifact_cache.invalidate(version)
            raise ActiveModelUnavailable from exc
        if self._artifact_cache is not None:
            self._artifact_cache.set(version, artifact)
        return deployment, artifact

    def active(self) -> Document:
        deployment, artifact = self._load_active_artifact(use_cache=False)
        return {
            **deployment,
            "evaluation_status": artifact.get("evaluation_status", "not_evaluated"),
        }

    def recommend(
        self, seed_product_ids: list[str], exclude_product_ids: list[str], limit: int
    ) -> Document:
        deployment, artifact = self._load_active_artifact(use_cache=True)
        version = str(deployment["model_version"])
        ranked = rank_recommendations(artifact, seed_product_ids, exclude_product_ids, limit)
        return {"model_version": version, **ranked}

    @classmethod
    def _validate(cls, artifact: Document, requested_version: str) -> None:
        try:
            if not isinstance(artifact, dict):
                raise TypeError
            if artifact.get("artifact_schema_version") != ARTIFACT_SCHEMA_VERSION:
                raise ValueError
            if artifact.get("model_version") != requested_version:
                raise ValueError
            UUID(str(artifact["dataset_id"]))
            if not isinstance(artifact.get("computed_at"), str):
                raise TypeError
            datetime.fromisoformat(artifact["computed_at"])
            if not isinstance(artifact.get("order_count"), int) or artifact["order_count"] < 0:
                raise ValueError
            for key, fields in (
                ("co_purchase_neighbors", ("pair_count", "confidence", "lift")),
                ("content_neighbors", ("similarity",)),
            ):
                neighbors = artifact.get(key)
                if not isinstance(neighbors, dict):
                    raise TypeError
                for source, rows in neighbors.items():
                    if not isinstance(source, str) or not isinstance(rows, list):
                        raise TypeError
                    for row in rows:
                        if not isinstance(row, dict) or not isinstance(row.get("product_id"), str):
                            raise TypeError
                        UUID(row["product_id"])
                        if row["product_id"] == source:
                            raise ValueError
                        for field in fields:
                            value = row.get(field)
                            if not isinstance(value, (int, float)) or not math.isfinite(value):
                                raise TypeError
                        if key == "co_purchase_neighbors":
                            if row["pair_count"] < 1 or not 0 <= row["confidence"] <= 1:
                                raise ValueError
                        elif not 0 <= row["similarity"] <= 1:
                            raise ValueError
        except (TypeError, ValueError, KeyError, AttributeError):
            raise ModelArtifactInvalid(requested_version) from None

    @staticmethod
    def _has_neighbor_graph(artifact: Document) -> bool:
        return "co_purchase_neighbors" in artifact or "content_neighbors" in artifact

    @staticmethod
    def _summary_metadata(artifact: Document) -> Document:
        version = artifact.get("model_version")
        dataset_id = artifact.get("dataset_id")
        computed_at = artifact.get("computed_at")
        if (
            not isinstance(version, str)
            or not isinstance(dataset_id, str)
            or not isinstance(computed_at, str)
        ):
            raise ModelArtifactInvalid(str(version))
        try:
            UUID(dataset_id)
            datetime.fromisoformat(computed_at)
        except ValueError:
            raise ModelArtifactInvalid(version) from None
        return {
            "model_version": version,
            "dataset_id": dataset_id,
            "computed_at": computed_at,
            "artifact_schema_version": artifact["artifact_schema_version"],
            "evaluation_status": artifact.get("evaluation_status", "not_evaluated"),
        }

    @staticmethod
    def _summary(artifact: Document) -> Document:
        version = artifact.get("model_version")
        if not isinstance(version, str):
            raise ModelArtifactInvalid(str(version))
        Models._validate(artifact, version)
        return {
            "model_version": version,
            "dataset_id": artifact["dataset_id"],
            "computed_at": artifact["computed_at"],
            "artifact_schema_version": artifact["artifact_schema_version"],
            "evaluation_status": artifact.get("evaluation_status", "not_evaluated"),
        }


def _validate_model_version(model_version: str) -> None:
    if (
        not model_version.startswith("rec-")
        or len(model_version) > 100
        or any(
            character not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
            for character in model_version
        )
    ):
        raise ModelNotFound(model_version)
