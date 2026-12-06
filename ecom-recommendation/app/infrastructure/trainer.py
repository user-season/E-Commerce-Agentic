"""Batch recommendation artifact adapter."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from app.application.evaluation import chronological_order_split, evaluate_model
from app.application.ports import Document
from app.infrastructure.co_purchase import compute_co_purchase
from app.infrastructure.content_similarity import compute_content_neighbors

MIN_ORDERS_FOR_STRICT_PAIR_SUPPORT = 5


def _effective_min_pair_count(rows: list[Document]) -> int:
    distinct_orders = len({str(row["order_id"]) for row in rows})
    return 2 if distinct_orders >= MIN_ORDERS_FOR_STRICT_PAIR_SUPPORT else 1


def build_recommendation_artifact(dataset: Document, dataset_id: UUID) -> tuple[Document, str]:
    purchases = dataset["purchase_rows"]
    if any("user_id" not in row for row in purchases):
        raise ValueError("This dataset predates user_id support; re-export it using dataset schema version 2.")

    catalog_rows = dataset["catalog_rows"]
    catalog_snapshot_at = dataset.get("metadata", {}).get("snapshot_at")
    if not catalog_snapshot_at:
        raise ValueError("Dataset is missing catalog snapshot metadata; re-create the dataset snapshot.")

    content = compute_content_neighbors(catalog_rows)

    # Phase 1: Leakage-free offline evaluation trained strictly on the chronological train split.
    train_rows, _, _ = chronological_order_split(purchases)
    _, eval_co_purchase = compute_co_purchase(
        train_rows, min_pair_count=_effective_min_pair_count(train_rows),
    )
    evaluation = evaluate_model(
        purchases,
        {
            "co_purchase_neighbors": eval_co_purchase,
            "content_neighbors": content,
        },
        catalog_snapshot_at,
        catalog_size=len(catalog_rows),
    )

    # Phase 2: Refit serving co-purchase graph on 100% of delivered purchases.
    order_count, co_purchase = compute_co_purchase(
        purchases, min_pair_count=_effective_min_pair_count(purchases),
    )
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
