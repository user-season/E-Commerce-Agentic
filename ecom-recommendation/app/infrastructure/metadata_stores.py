"""Metadata repositories backed by SQL and JSON objects backed by object storage."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import desc, select

from app.infrastructure.metadata_db import (
    DatasetRecord,
    DeploymentRecord,
    MetadataDatabase,
    ModelRecord,
    TrainingJobRecord,
    WorkerHeartbeatRecord,
)


class DatasetMetadataStore:
    def __init__(self, database: MetadataDatabase, objects: Any):
        self._database = database
        self._objects = objects

    def save(self, dataset_id: UUID, document: dict[str, Any]) -> None:
        object_key = f"datasets/{dataset_id}/manifest.json" if "manifest" in document else f"datasets/{dataset_id}/snapshot.json"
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
            self._objects.put_json(object_key, document.get("manifest", document))
            session.commit()

    def get(self, dataset_id: UUID) -> dict[str, Any] | None:
        with self._database.session() as session:
            record = session.get(DatasetRecord, str(dataset_id))
        if record is None:
            return None
        if record.status == "uploading":
            document = self._objects.get_json(f"datasets/{dataset_id}/staging.json")
            return {"dataset_id": str(dataset_id), "status": record.status, "metadata": record.metadata_json, "batches": document.get("batches", {}) if document else {}}
        if record.object_key.endswith("/manifest.json"):
            manifest = self._objects.get_json(record.object_key)
            if manifest is None:
                return None
            return {"dataset_id": str(dataset_id), "status": "ready", "metadata": record.metadata_json, "manifest": manifest}
        return self._objects.get_json(record.object_key)

    def save_batch(self, dataset_id: UUID, kind: str, index: int, payload: bytes) -> None:
        key = f"datasets/{dataset_id}/batches/{kind}/{index}.parquet"
        self._objects.put_bytes(key, payload, "application/vnd.apache.parquet")
        with self._database.session() as session:
            record = session.get(DatasetRecord, str(dataset_id))
            if record is None or record.status != "uploading":
                raise OSError("Dataset is not in the uploading state")
            uploaded_batches = dict(record.metadata_json.get("uploaded_batches", {}))
            uploaded_batches[kind] = sorted(set(uploaded_batches.get(kind, [])) | {index})
            record.metadata_json = {**record.metadata_json, "uploaded_batches": uploaded_batches}
            session.commit()
        staged = self._objects.get_json(f"datasets/{dataset_id}/staging.json")
        if staged is not None:
            staged["batches"] = uploaded_batches
            self._objects.put_json(f"datasets/{dataset_id}/staging.json", staged)

    def stage(self, dataset_id: UUID, metadata: dict[str, Any]) -> None:
        self._objects.put_json(f"datasets/{dataset_id}/staging.json", {"dataset_id": str(dataset_id), "status": "uploading", "metadata": metadata, "batches": {"purchases": [], "catalog": []}})
        with self._database.session() as session:
            session.merge(
                DatasetRecord(
                    dataset_id=str(dataset_id),
                    object_key=f"datasets/{dataset_id}/manifest.json",
                    status="uploading",
                    metadata_json=metadata,
                    created_at=_parse_datetime(metadata["created_at"]),
                )
            )
            session.commit()

    def get_staged(self, dataset_id: UUID) -> dict[str, Any] | None:
        with self._database.session() as session:
            record = session.get(DatasetRecord, str(dataset_id))
        if record is None or record.status != "uploading":
            return None
        return self._objects.get_json(f"datasets/{dataset_id}/staging.json")

    def get_batch(self, dataset_id: UUID, kind: str, index: int) -> bytes | None:
        return self._objects.get_bytes(f"datasets/{dataset_id}/batches/{kind}/{index}.parquet")

    def delete_batch(self, dataset_id: UUID, kind: str, index: int) -> None:
        self._objects.delete(f"datasets/{dataset_id}/batches/{kind}/{index}.parquet")

    def list_batches(self, dataset_id: UUID, kind: str) -> list[int]:
        staged = self.get_staged(dataset_id)
        if staged is not None:
            return sorted(staged.get("batches", {}).get(kind, []))
        with self._database.session() as session:
            record = session.get(DatasetRecord, str(dataset_id))
        return sorted(record.metadata_json.get("uploaded_batches", {}).get(kind, [])) if record else []

    def finalize(self, dataset_id: UUID, document: dict[str, Any]) -> None:
        manifest_key = f"datasets/{dataset_id}/manifest.json"
        self._objects.put_json(manifest_key, document["manifest"])
        metadata = document["metadata"]
        with self._database.session() as session:
            record = session.get(DatasetRecord, str(dataset_id))
            if record is None:
                raise OSError("Staged dataset record disappeared before finalize")
            record.object_key = manifest_key
            record.status = "ready"
            record.metadata_json = {key: value for key, value in metadata.items() if key != "uploaded_batches"}
            record.created_at = _parse_datetime(metadata["created_at"])
            session.commit()

    def delete_staged(self, dataset_id: UUID) -> None:
        with self._database.session() as session:
            record = session.get(DatasetRecord, str(dataset_id))
            if record is not None and record.status == "uploading":
                session.delete(record)
                session.commit()

    def delete(self, dataset_id: UUID) -> bool:
        with self._database.session() as session:
            record = session.get(DatasetRecord, str(dataset_id))
            if record is None:
                return False
            object_key = record.object_key
            uploaded_batches = dict(record.metadata_json.get("uploaded_batches", {}))
            is_uploading = record.status == "uploading"

        batch_keys: set[str] = set()
        if object_key.endswith("/manifest.json"):
            manifest = self._objects.get_json(object_key)
            if isinstance(manifest, dict):
                for batch in manifest.get("batches", []):
                    key = batch.get("object_key")
                    if isinstance(key, str):
                        batch_keys.add(key)

        staging_key = f"datasets/{dataset_id}/staging.json"
        if is_uploading:
            staged = self._objects.get_json(staging_key)
            if isinstance(staged, dict):
                for kind, indexes in staged.get("batches", {}).items():
                    for index in indexes:
                        batch_keys.add(f"datasets/{dataset_id}/batches/{kind}/{index}.parquet")
            for kind, indexes in uploaded_batches.items():
                for index in indexes:
                    batch_keys.add(f"datasets/{dataset_id}/batches/{kind}/{index}.parquet")

        for key in batch_keys:
            self._objects.delete(key)
        self._objects.delete(staging_key)
        self._objects.delete(object_key)

        with self._database.session() as session:
            record = session.get(DatasetRecord, str(dataset_id))
            if record is not None:
                session.delete(record)
                session.commit()
        return True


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
                        for key in (
                            "model_version", "dataset_id", "computed_at", "evaluation_status",
                            "artifact_schema_version",
                        )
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
        return [
            {
                **record.metadata_json,
                "artifact_schema_version": record.metadata_json.get("artifact_schema_version", 1),
                "evaluation_status": record.metadata_json.get("evaluation_status", "not_evaluated"),
            }
            for record in records
        ]

    def delete_artifact(self, model_version: str) -> bool:
        with self._database.session() as session:
            record = session.get(ModelRecord, model_version)
            if record is None:
                return False
            object_key = record.object_key

        self._objects.delete(object_key)
        with self._database.session() as session:
            record = session.get(ModelRecord, model_version)
            if record is not None:
                session.delete(record)
                session.commit()
        return True

    def save_active_deployment(self, document: dict[str, Any]) -> None:
        with self._database.session() as session:
            session.merge(DeploymentRecord(environment="production", document=document))
            session.commit()

    def get_active_deployment(self) -> dict[str, Any] | None:
        with self._database.session() as session:
            record = session.get(DeploymentRecord, "production")
        return record.document if record else None

    def ping_database(self) -> float:
        return self._database.ping()

    def record_worker_heartbeat(
        self,
        worker_id: str,
        status: str = "idle",
        active_job_id: str | None = None,
    ) -> None:
        now = datetime.now(timezone.utc)
        with self._database.session() as session:
            session.merge(
                WorkerHeartbeatRecord(
                    worker_id=worker_id,
                    status=status,
                    active_job_id=active_job_id,
                    last_seen_at=now,
                )
            )
            session.commit()

    def get_latest_worker_heartbeat(self) -> dict[str, Any] | None:
        with self._database.session() as session:
            record = session.scalar(
                select(WorkerHeartbeatRecord)
                .order_by(desc(WorkerHeartbeatRecord.last_seen_at))
                .limit(1)
            )
        if record is None:
            return None
        last_seen = record.last_seen_at
        if last_seen.tzinfo is None:
            last_seen = last_seen.replace(tzinfo=timezone.utc)
        return {
            "worker_id": record.worker_id,
            "status": record.status,
            "active_job_id": record.active_job_id,
            "last_seen_at": last_seen.isoformat(),
        }


def _parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)
