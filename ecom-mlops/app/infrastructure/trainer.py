"""Batch recommendation artifact adapter."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from app.application.evaluation import chronological_order_split, evaluate_model
from app.application.ports import Document
from app.infrastructure.co_purchase import compute_co_purchase
from app.infrastructure.content_similarity import compute_content_neighbors


def build_recommendation_artifact(dataset: Document, dataset_id: UUID) -> tuple[Document, str]:
    purchases = dataset["purchase_rows"]
    if any("user_id" not in row for row in purchases):
        raise ValueError("This dataset predates user_id support; re-export it using dataset schema version 2.")

    train_rows, _, _ = chronological_order_split(purchases)
    order_count, co_purchase = compute_co_purchase(train_rows)
    content = compute_content_neighbors(dataset["catalog_rows"])
    catalog_snapshot_at = dataset.get("metadata", {}).get("snapshot_at")
    if not catalog_snapshot_at:
        raise ValueError("Dataset is missing catalog snapshot metadata; re-create the dataset snapshot.")
    evaluation = evaluate_model(purchases, {
        "co_purchase_neighbors": co_purchase,
        "content_neighbors": content,
    }, catalog_snapshot_at)
    model_version = f"rec-{datetime.now(UTC).strftime('%Y%m%dT%H%M%S%fZ')}-{uuid4().hex[:8]}"
    return {
        "artifact_schema_version": 1,
        "model_version": model_version,
        "dataset_id": str(dataset_id),
        "computed_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "order_count": order_count,
        "co_purchase_neighbors": co_purchase,
        "content_neighbors": content,
        **evaluation,
    }, model_version
