"""Temporal split and offline recommendation evaluation guarantees."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from app.application.evaluation import chronological_order_split, evaluate_model

USER_ID = "40000000-0000-0000-0000-000000000001"
SEED = "20000000-0000-0000-0000-000000000001"
RANKED = "20000000-0000-0000-0000-000000000002"
RELEVANT = "20000000-0000-0000-0000-000000000003"
UNRANKED = "20000000-0000-0000-0000-000000000004"


def purchase(order_number, product_id, when, user_id=USER_ID):
    return {
        "order_id": f"10000000-0000-0000-0000-{order_number:012d}",
        "user_id": user_id,
        "product_id": product_id,
        "purchased_at": when.isoformat().replace("+00:00", "Z"),
        "quantity": 1,
    }


def ordered_purchases(count=5):
    start = datetime(2026, 1, 1, tzinfo=UTC)
    return [
        purchase(index, SEED, start + timedelta(days=index))
        for index in range(1, count + 1)
    ]


def test_chronological_split_is_stable_and_keeps_each_order_intact():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    rows = []
    for order_number, day in ((1, 1), (2, 2), (3, 3), (4, 3), (5, 3)):
        when = start + timedelta(days=day)
        rows.extend([
            purchase(order_number, SEED, when),
            purchase(order_number, RANKED, when),
        ])

    train, test, boundary = chronological_order_split(list(reversed(rows)))
    train_orders = {row["order_id"] for row in train}
    test_orders = {row["order_id"] for row in test}

    assert len(train_orders) == 4
    assert len(test_orders) == 1
    assert train_orders.isdisjoint(test_orders)
    assert test_orders == {"10000000-0000-0000-0000-000000000005"}
    assert boundary == "2026-01-04T00:00:00Z"
    original_train, original_test, original_boundary = chronological_order_split(rows)
    assert {row["order_id"] for row in original_train} == train_orders
    assert {row["order_id"] for row in original_test} == test_orders
    assert original_boundary == boundary


def test_evaluation_reports_known_hit_recall_and_ndcg_values():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    rows = [purchase(index, SEED, start + timedelta(days=index)) for index in range(1, 5)]
    rows.extend([
        purchase(5, RELEVANT, start + timedelta(days=5)),
        purchase(5, UNRANKED, start + timedelta(days=5)),
    ])
    artifact = {
        "co_purchase_neighbors": {
            SEED: [
                {"product_id": RANKED, "pair_count": 2, "lift": 2.0, "confidence": 1.0},
                {"product_id": RELEVANT, "pair_count": 1, "lift": 2.0, "confidence": 0.5},
            ],
        },
        "content_neighbors": {},
    }

    result = evaluate_model(rows, artifact, "2026-01-06T00:00:00Z")

    assert result["evaluation_status"] == "evaluated"
    assert result["train_order_count"] == 4
    assert result["test_order_count"] == 1
    assert result["evaluated_interactions"] == 1
    assert result["evaluated_users"] == 1
    assert result["unevaluable_interactions"] == 0
    assert result["catalog_snapshot_at"] == "2026-01-06T00:00:00Z"
    assert result["metrics"]["hit_rate_at_10"] == 1.0
    assert result["metrics"]["recall_at_10"] == 0.5
    assert result["metrics"]["ndcg_at_10"] == pytest.approx((1 / 1.584962500721156) / (1 + 1 / 1.584962500721156))
    assert result["baselines"]["hybrid"] == result["metrics"]
    assert result["baselines"]["co_purchase_only"] == result["metrics"]
    assert result["baselines"]["content_only"]["hit_rate_at_10"] == 0.0
    assert result["baselines"]["popularity"]["hit_rate_at_10"] == 0.0
    assert result["catalog_coverage"] is not None


def test_evaluation_does_not_use_a_users_future_test_interaction_as_a_seed():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    rows = [purchase(index, SEED, start + timedelta(days=index)) for index in range(1, 9)]
    rows.extend([
        purchase(9, RELEVANT, start + timedelta(days=9)),
        purchase(10, RANKED, start + timedelta(days=10)),
    ])
    artifact = {
        "co_purchase_neighbors": {
            RANKED: [{"product_id": RELEVANT, "pair_count": 1, "lift": 2.0, "confidence": 1.0}],
        },
        "content_neighbors": {},
    }

    result = evaluate_model(rows, artifact, "2026-01-12T00:00:00Z")

    assert result["evaluated_interactions"] == 2
    assert result["metrics"]["hit_rate_at_10"] == 0.0


def test_events_without_prior_user_history_are_unevaluable_not_misses():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    rows = [
        purchase(index, SEED, start + timedelta(days=index), user_id=str(UUID(int=index)))
        for index in range(1, 6)
    ]

    result = evaluate_model(rows, {"co_purchase_neighbors": {}, "content_neighbors": {}}, "2026-01-07T00:00:00Z")

    assert result["evaluation_status"] == "not_evaluated"
    assert result["evaluated_interactions"] == 0
    assert result["evaluated_users"] == 0
    assert result["unevaluable_interactions"] == 1
    assert result["metrics"] == {
        "hit_rate_at_10": None,
        "recall_at_10": None,
        "ndcg_at_10": None,
    }


def test_evaluation_without_holdout_order_returns_train_only_split():
    train, test, boundary = chronological_order_split(ordered_purchases(1))

    assert len(train) == 1
    assert test == []
    assert boundary is None


def test_evaluation_requires_at_least_one_distinct_order():
    with pytest.raises(ValueError, match="at least one distinct order"):
        chronological_order_split([])
