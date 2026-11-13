"""Batch recommendation artifact adapter."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from app.application.ports import Document
from app.infrastructure.co_purchase import compute_co_purchase
from app.infrastructure.content_similarity import compute_content_neighbors


def build_recommendation_artifact(dataset: Document, dataset_id: UUID) -> tuple[Document, str]:
    order_count, co_purchase = compute_co_purchase(dataset["purchase_rows"])
    content = compute_content_neighbors(dataset["catalog_rows"])
    model_version = f"rec-{datetime.now(UTC).strftime('%Y%m%dT%H%M%S%fZ')}-{uuid4().hex[:8]}"
    return {
        "artifact_schema_version": 1,
        "model_version": model_version,
        "dataset_id": str(dataset_id),
        "computed_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "order_count": order_count,
        "co_purchase_neighbors": co_purchase,
        "content_neighbors": content,
    }, model_version
