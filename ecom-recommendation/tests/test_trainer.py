from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.infrastructure.trainer import build_recommendation_artifact

USER_ID = "40000000-0000-0000-0000-000000000001"
PRODUCT_A = "20000000-0000-0000-0000-000000000001"
PRODUCT_B = "20000000-0000-0000-0000-000000000002"
PRODUCT_C = "20000000-0000-0000-0000-000000000003"
SNAPSHOT_AT = "2026-11-13T00:00:00Z"


def dataset_with_orders(products_by_order):
    start = datetime(2026, 11, 1, tzinfo=UTC)
    purchase_rows = []
    for order_number, products in enumerate(products_by_order, start=1):
        purchased_at = (start + timedelta(days=order_number)).isoformat().replace("+00:00", "Z")
        order_id = f"10000000-0000-0000-0000-{order_number:012d}"
        purchase_rows.extend(
            {
                "order_id": order_id,
                "user_id": USER_ID,
                "product_id": product_id,
                "purchased_at": purchased_at,
                "quantity": 1,
            }
            for product_id in products
        )
    return {
        "purchase_rows": purchase_rows,
        "catalog_rows": [
            {"product_id": PRODUCT_A, "name": "cotton shirt", "description": "soft cotton"},
            {"product_id": PRODUCT_B, "name": "cotton trousers", "description": "cotton clothing"},
            {"product_id": PRODUCT_C, "name": "wool hat", "description": "warm wool"},
        ],
        "metadata": {"snapshot_at": SNAPSHOT_AT},
    }


def test_trainer_evaluates_without_leakage_and_refits_full_serving_artifact():
    # First 4 orders contain (A, B); last 2 held-out orders contain (A, C).
    # Evaluation must NOT leak (A, C) into co-purchase metrics, while the final
    # serving artifact refits on all 6 orders (and keeps (A, C) since pair_count == 2).
    artifact, _ = build_recommendation_artifact(
        dataset_with_orders([[PRODUCT_A, PRODUCT_B]] * 4 + [[PRODUCT_A, PRODUCT_C]] * 2), uuid4()
    )

    assert artifact["train_order_count"] == 4
    assert artifact["test_order_count"] == 2
    assert artifact["order_count"] == 6
    assert artifact["baselines"]["co_purchase_only"]["hit_rate_at_10"] == 0.0
    assert PRODUCT_C in {neighbor["product_id"] for neighbor in artifact["co_purchase_neighbors"][PRODUCT_A]}
    assert artifact["catalog_snapshot_at"] == SNAPSHOT_AT
    assert set(artifact["baselines"]) == {"hybrid", "co_purchase_only", "content_only", "popularity"}
    assert artifact["catalog_coverage"] is not None


def test_trainer_filters_single_occurrence_co_purchase_noise_when_enough_orders():
    artifact, _ = build_recommendation_artifact(
        dataset_with_orders([[PRODUCT_A, PRODUCT_B]] * 4 + [[PRODUCT_A, PRODUCT_C]]), uuid4()
    )

    assert artifact["order_count"] == 5
    assert PRODUCT_B in {neighbor["product_id"] for neighbor in artifact["co_purchase_neighbors"][PRODUCT_A]}
    assert PRODUCT_C not in {neighbor["product_id"] for neighbor in artifact["co_purchase_neighbors"][PRODUCT_A]}


def test_trainer_rejects_legacy_dataset_without_user_id():
    dataset = dataset_with_orders([[PRODUCT_A], [PRODUCT_B]])
    del dataset["purchase_rows"][0]["user_id"]

    with pytest.raises(ValueError, match="re-export it using dataset schema version 2"):
        build_recommendation_artifact(dataset, uuid4())
