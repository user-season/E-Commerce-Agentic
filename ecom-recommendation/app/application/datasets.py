"""Dataset snapshot persistence and metadata use cases."""

import hashlib
from datetime import UTC, datetime
from uuid import UUID, uuid4

from app.application.parquet_datasets import decode_parquet_batch
from app.application.ports import DatasetRepository, Document
from app.domain.errors import DatasetNotFound, StorageUnavailable


class Datasets:
    def __init__(self, repository: DatasetRepository):
        self.repository = repository

    def create(self, snapshot: Document) -> Document:
        dataset_id = uuid4()
        purchases = snapshot["purchase_rows"]
        metadata = {
            "dataset_id": str(dataset_id),
            "source": snapshot["source"],
            "snapshot_at": _utc(snapshot["snapshot_at"]),
            "source_range": {key: _utc(value) for key, value in snapshot["source_range"].items()},
            "schema_version": 2,
            "purchase_row_count": len(purchases),
            "delivered_order_count": len({row["order_id"] for row in purchases}),
            "distinct_product_count": len({row["product_id"] for row in purchases}),
            "catalog_product_count": len(snapshot["catalog_rows"]),
            "created_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        }
        document = {
            "dataset_id": str(dataset_id), "status": "ready", "metadata": metadata,
            "purchase_rows": purchases, "catalog_rows": snapshot["catalog_rows"],
        }
        try:
            self.repository.save(dataset_id, document)
        except OSError as exc:
            raise StorageUnavailable from exc
        return document

    def stage(self, metadata: Document) -> Document:
        dataset_id = uuid4()
        staged_metadata = {
            "dataset_id": str(dataset_id),
            "source": metadata["source"],
            "snapshot_at": _utc(metadata["snapshot_at"]),
            "source_range": {key: _utc(value) for key, value in metadata["source_range"].items()},
            "schema_version": 3,
            "purchase_row_count": metadata["purchase_row_count"],
            "catalog_product_count": metadata["catalog_row_count"],
            "created_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        }
        try:
            self.repository.stage(dataset_id, staged_metadata)
        except OSError as exc:
            raise StorageUnavailable from exc
        return {"dataset_id": str(dataset_id), "status": "uploading", "metadata": staged_metadata}

    def upload_batch(self, dataset_id: UUID, kind: str, index: int, payload: bytes) -> Document:
        staged = self.repository.get_staged(dataset_id)
        if staged is None:
            raise DatasetNotFound(dataset_id)
        if kind not in {"purchases", "catalog"} or index < 0:
            raise InvalidDatasetBatchPath
        if index in self.repository.list_batches(dataset_id, kind):
            raise DatasetBatchAlreadyExists
        rows = decode_parquet_batch(kind, payload)
        try:
            self.repository.save_batch(dataset_id, kind, index, payload)
        except OSError as exc:
            raise StorageUnavailable from exc
        return {
            "dataset_id": str(dataset_id),
            "kind": kind,
            "batch_index": index,
            "row_count": len(rows),
            "byte_size": len(payload),
        }

    def finalize(self, dataset_id: UUID) -> Document:
        staged = self.repository.get_staged(dataset_id)
        if staged is None:
            document = self.repository.get(dataset_id)
            if document is not None and document.get("status") == "ready":
                return document
            raise DatasetNotFound(dataset_id)

        metadata = staged["metadata"]
        purchase_indexes = self.repository.list_batches(dataset_id, "purchases")
        catalog_indexes = self.repository.list_batches(dataset_id, "catalog")
        if not _contiguous(purchase_indexes) or not _contiguous(catalog_indexes):
            raise DatasetBatchesIncomplete
        if not purchase_indexes and metadata["purchase_row_count"] != 0:
            raise DatasetBatchesIncomplete

        batch_entries = []
        catalog_ids: set[str] = set()
        purchase_product_ids: set[str] = set()
        order_ids: set[str] = set()
        purchase_row_count = catalog_row_count = 0
        distinct_purchase_products: set[str] = set()
        source_range = metadata["source_range"]
        start, end = _as_datetime(source_range["start"]), _as_datetime(source_range["end"])
        snapshot_at = _as_datetime(metadata["snapshot_at"])
        for kind, indexes in (("purchases", purchase_indexes), ("catalog", catalog_indexes)):
            for index in indexes:
                payload = self.repository.get_batch(dataset_id, kind, index)
                if payload is None:
                    raise DatasetBatchesIncomplete
                rows = decode_parquet_batch(kind, payload)
                if kind == "catalog":
                    ids = [row["product_id"] for row in rows]
                    if len(ids) != len(set(ids)) or catalog_ids.intersection(ids):
                        raise DatasetProductMappingInvalid
                    catalog_ids.update(ids)
                    catalog_row_count += len(rows)
                else:
                    for row in rows:
                        purchased_at = _as_datetime(row["purchased_at"])
                        if not start <= purchased_at <= end or purchased_at > snapshot_at:
                            raise DatasetSnapshotInvalid
                        purchase_product_ids.add(row["product_id"])
                        distinct_purchase_products.add(row["product_id"])
                        order_ids.add(row["order_id"])
                    purchase_row_count += len(rows)
                batch_entries.append({
                    "kind": kind,
                    "batch_index": index,
                    "object_key": f"datasets/{dataset_id}/batches/{kind}/{index}.parquet",
                    "row_count": len(rows),
                    "byte_size": len(payload),
                    "sha256": hashlib.sha256(payload).hexdigest(),
                })

        if purchase_row_count != metadata["purchase_row_count"] or catalog_row_count != metadata["catalog_product_count"]:
            raise DatasetBatchesIncomplete
        if not purchase_product_ids.issubset(catalog_ids):
            raise DatasetProductMappingInvalid

        ready_metadata = {
            **metadata,
            "delivered_order_count": len(order_ids),
            "distinct_product_count": len(distinct_purchase_products),
        }
        manifest = {
            "format": "parquet_batches",
            "schema_version": 3,
            "dataset_id": str(dataset_id),
            "source": metadata["source"],
            "snapshot_at": metadata["snapshot_at"],
            "source_range": source_range,
            "purchase_row_count": purchase_row_count,
            "catalog_row_count": catalog_row_count,
            "batches": batch_entries,
        }
        document = {
            "dataset_id": str(dataset_id),
            "status": "ready",
            "metadata": ready_metadata,
            "manifest": manifest,
        }
        try:
            self.repository.finalize(dataset_id, document)
            self.repository.delete_staged(dataset_id)
        except OSError as exc:
            raise StorageUnavailable from exc
        return document

    def get(self, dataset_id: UUID) -> Document:
        document = self.repository.get(dataset_id)
        if document is None:
            raise DatasetNotFound(dataset_id)
        if document.get("status") == "uploading":
            raise DatasetNotReady(dataset_id)
        if "manifest" not in document and "purchase_rows" not in document:
            document["manifest"] = document
        if "manifest" in document and "purchase_rows" not in document:
            document = self._materialize_manifest(dataset_id, document)
        return document

    def delete(self, dataset_id: UUID) -> None:
        try:
            deleted = self.repository.delete(dataset_id)
        except OSError as exc:
            raise StorageUnavailable from exc
        if not deleted:
            raise DatasetNotFound(dataset_id)

    def _materialize_manifest(self, dataset_id: UUID, document: Document) -> Document:
        purchases = []
        catalog = []
        for batch in document["manifest"]["batches"]:
            payload = self.repository.get_batch(dataset_id, batch["kind"], batch["batch_index"])
            if payload is None or hashlib.sha256(payload).hexdigest() != batch["sha256"]:
                raise StorageUnavailable
            rows = decode_parquet_batch(batch["kind"], payload)
            (purchases if batch["kind"] == "purchases" else catalog).extend(rows)
        return {**document, "purchase_rows": purchases, "catalog_rows": catalog}


class DatasetBatchesIncomplete(Exception):
    pass


class DatasetProductMappingInvalid(Exception):
    pass


class DatasetSnapshotInvalid(Exception):
    pass


class DatasetNotReady(Exception):
    pass


class DatasetBatchAlreadyExists(Exception):
    pass


class InvalidDatasetBatchPath(Exception):
    pass


def _contiguous(indexes: list[int]) -> bool:
    return indexes == list(range(len(indexes)))


def _as_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _utc(value: str) -> str:
    return datetime.fromisoformat(value).astimezone(UTC).isoformat().replace("+00:00", "Z")
