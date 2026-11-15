"""Dataset snapshot persistence and metadata use cases."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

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

    def get(self, dataset_id: UUID) -> Document:
        document = self.repository.get(dataset_id)
        if document is None:
            raise DatasetNotFound(dataset_id)
        return document


def _utc(value: str) -> str:
    return datetime.fromisoformat(value).astimezone(UTC).isoformat().replace("+00:00", "Z")
