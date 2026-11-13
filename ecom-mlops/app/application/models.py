"""Model registry, deployment selection, and recommendation use cases."""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import UTC, datetime
from uuid import UUID
from typing import Any

from app.application.ports import Document, TrainingRepository
from app.domain.errors import (
    ActiveModelUnavailable,
    ModelArtifactInvalid,
    ModelNotFound,
    StorageUnavailable,
)

ARTIFACT_SCHEMA_VERSION = 1


class Models:
    def __init__(self, repository: TrainingRepository):
        self.repository = repository

    def list(self) -> list[Document]:
        summaries = []
        for artifact in self.repository.list_artifacts():
            try:
                summaries.append(self._summary(artifact))
            except (ModelArtifactInvalid, TypeError, AttributeError):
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
        return deployment

    def active(self) -> Document:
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
        artifact = self.repository.get_artifact(version)
        if artifact is None:
            raise ActiveModelUnavailable
        try:
            self._validate(artifact, version)
        except ModelArtifactInvalid as exc:
            raise ActiveModelUnavailable from exc
        return {**deployment, "evaluation_status": "not_evaluated"}

    def recommend(
        self, seed_product_ids: list[str], exclude_product_ids: list[str], limit: int
    ) -> Document:
        deployment = self.active()
        version = deployment["model_version"]
        artifact = self.repository.get_artifact(str(version))
        if artifact is None:
            raise ActiveModelUnavailable

        excluded = set(seed_product_ids) | set(exclude_product_ids)
        co_scores: dict[str, float] = defaultdict(float)
        content_scores: dict[str, float] = defaultdict(float)
        for seed in seed_product_ids:
            for neighbor in artifact["co_purchase_neighbors"].get(seed, []):
                product_id = str(neighbor["product_id"])
                if product_id not in excluded:
                    co_scores[product_id] += _co_purchase_score(neighbor)
            for neighbor in artifact["content_neighbors"].get(seed, []):
                product_id = str(neighbor["product_id"])
                if product_id not in excluded:
                    content_scores[product_id] += _finite_score(neighbor["similarity"])

        max_co = max(co_scores.values(), default=0.0)
        max_content = max(content_scores.values(), default=0.0)
        has_co_purchase = max_co > 0
        combined: dict[str, tuple[float, list[str]]] = {}
        for product_id in co_scores.keys() | content_scores.keys():
            co = co_scores[product_id] / max_co if max_co else 0.0
            content = content_scores[product_id] / max_content if max_content else 0.0
            score = 0.7 * co + 0.3 * content if has_co_purchase else content
            reasons = []
            if co_scores[product_id] > 0:
                reasons.append("frequently_bought_together")
            if content_scores[product_id] > 0:
                reasons.append("similar_content")
            combined[product_id] = score, reasons
        ordered = sorted(combined.items(), key=lambda item: (-item[1][0], item[0]))[:limit]
        return {
            "model_version": version,
            "strategy": "hybrid" if has_co_purchase else "content_only",
            "items": [
                {"product_id": product_id, "score": score, "reasons": reasons}
                for product_id, (score, reasons) in ordered
            ],
        }

    @classmethod
    def _validate(cls, artifact: Document, requested_version: str) -> None:
        try:
            if not isinstance(artifact, dict):
                raise ValueError
            if artifact.get("artifact_schema_version") != ARTIFACT_SCHEMA_VERSION:
                raise ValueError
            if artifact.get("model_version") != requested_version:
                raise ValueError
            UUID(str(artifact["dataset_id"]))
            if not isinstance(artifact.get("computed_at"), str):
                raise ValueError
            datetime.fromisoformat(str(artifact["computed_at"]).replace("Z", "+00:00"))
            if not isinstance(artifact.get("order_count"), int) or artifact["order_count"] < 0:
                raise ValueError
            for key, fields in (
                ("co_purchase_neighbors", ("pair_count", "confidence", "lift")),
                ("content_neighbors", ("similarity",)),
            ):
                neighbors = artifact.get(key)
                if not isinstance(neighbors, dict):
                    raise ValueError
                for source, rows in neighbors.items():
                    if not isinstance(source, str) or not isinstance(rows, list):
                        raise ValueError
                    for row in rows:
                        if not isinstance(row, dict) or not isinstance(row.get("product_id"), str):
                            raise ValueError
                        UUID(row["product_id"])
                        if row["product_id"] == source:
                            raise ValueError
                        for field in fields:
                            value = row.get(field)
                            if not isinstance(value, (int, float)) or not math.isfinite(value):
                                raise ValueError
                        if key == "co_purchase_neighbors":
                            if row["pair_count"] < 1 or not 0 <= row["confidence"] <= 1:
                                raise ValueError
                        elif not 0 <= row["similarity"] <= 1:
                            raise ValueError
        except (TypeError, ValueError, KeyError, AttributeError):
            raise ModelArtifactInvalid(requested_version) from None

    @staticmethod
    def _summary(artifact: Document) -> Document:
        version = artifact.get("model_version")
        Models._validate(artifact, str(version))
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


def _finite_score(value: Any) -> float:
    return max(float(value), 0.0) if isinstance(value, (int, float)) and math.isfinite(value) else 0.0


def _co_purchase_score(neighbor: Document) -> float:
    pair_count = _finite_score(neighbor["pair_count"])
    lift = _finite_score(neighbor["lift"])
    return pair_count * max(lift - 1.0, 0.0)
