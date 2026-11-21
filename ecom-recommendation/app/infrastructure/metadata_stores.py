"""Metadata repositories backed by SQL and JSON objects backed by object storage."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select

from app.infrastructure.metadata_db import (
    DatasetRecord,
    DeploymentRecord,
    MetadataDatabase,
    ModelRecord,
    TrainingJobRecord,
)


class DatasetMetadataStore:
    def __init__(self, database: MetadataDatabase, objects: Any):
        self._database = database
        self._objects = objects

    def save(self, dataset_id: UUID, document: dict[str, Any]) -> None:
        object_key = f"datasets/{dataset_id}/snapshot.json"
        metadata = document["metadata"]
        with self._database.session() as session:
            session.merge(
                DatasetRecord(
                    dataset_id=str(dataset_id),
                    object_key=object_key,
                    status=document["status"],
                    metadata_json=metadata,
                    created_at=_parse_datetime(metadata["created_at"]),
                )
            )
            self._objects.put_json(object_key, document)
            session.commit()

    def get(self, dataset_id: UUID) -> dict[str, Any] | None:
        with self._database.session() as session:
            record = session.get(DatasetRecord, str(dataset_id))
        if record is None:
            return None
        return self._objects.get_json(record.object_key)


class TrainingMetadataStore:
    def __init__(self, database: MetadataDatabase, objects: Any):
        self._database = database
        self._objects = objects

    def save_job(self, job_id: UUID, document: dict[str, Any]) -> None:
        with self._database.session() as session:
            session.merge(
                TrainingJobRecord(
                    job_id=str(job_id),
                    dataset_id=document["dataset_id"],
                    status=document["status"],
                    created_at=_parse_datetime(document["created_at"]),
                    document=document,
                )
            )
            session.commit()

    def get_job(self, job_id: UUID) -> dict[str, Any] | None:
        with self._database.session() as session:
            record = session.get(TrainingJobRecord, str(job_id))
        return record.document if record else None

    def claim_next_job(self) -> dict[str, Any] | None:
        with self._database.session() as session:
            record = session.scalar(
                select(TrainingJobRecord)
                .where(TrainingJobRecord.status == "queued")
                .order_by(TrainingJobRecord.created_at)
                .with_for_update(skip_locked=True)
            )
            if record is None:
                return None
            document = {**record.document, "status": "running"}
            record.status = "running"
            record.document = document
            session.commit()
            return document

    def save_artifact(self, model_version: str, document: dict[str, Any]) -> str:
        object_key = f"models/{model_version}/artifact.json"
        with self._database.session() as session:
            session.merge(
                ModelRecord(
                    model_version=model_version,
                    dataset_id=document["dataset_id"],
                    object_key=object_key,
                    metadata_json={
                        key: document[key]
                        for key in ("model_version", "dataset_id", "computed_at", "evaluation_status")
                        if key in document
                    },
                    created_at=_parse_datetime(document["computed_at"]),
                )
            )
            self._objects.put_json(object_key, document)
            session.commit()
        return object_key

    def get_artifact(self, model_version: str) -> dict[str, Any] | None:
        with self._database.session() as session:
            record = session.get(ModelRecord, model_version)
        return self._objects.get_json(record.object_key) if record else None

    def list_artifacts(self) -> list[dict[str, Any]]:
        with self._database.session() as session:
            records = session.scalars(select(ModelRecord).order_by(ModelRecord.model_version)).all()
        artifacts = []
        for record in records:
            artifact = self._objects.get_json(record.object_key)
            if artifact is not None:
                artifacts.append(artifact)
        return artifacts

    def save_active_deployment(self, document: dict[str, Any]) -> None:
        with self._database.session() as session:
            session.merge(DeploymentRecord(environment="production", document=document))
            session.commit()

    def get_active_deployment(self) -> dict[str, Any] | None:
        with self._database.session() as session:
            record = session.get(DeploymentRecord, "production")
        return record.document if record else None


def _parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
