"""Leakage-safe chronological evaluation for personalized recommendations."""

from collections import defaultdict
from datetime import UTC, datetime
from math import log2
from typing import Any

from app.application.ports import Document
from app.application.ranking import rank_recommendations


def chronological_order_split(
    purchases: list[Document], train_fraction: float = 0.8,
) -> tuple[list[Document], list[Document], str]:
    orders: dict[str, dict[str, Any]] = {}
    for row in purchases:
        order_id = str(row["order_id"])
        user_id = str(row["user_id"])
        purchased_at = _parse_time(row["purchased_at"])
        order = orders.get(order_id)
        if order is None:
            orders[order_id] = {"user_id": user_id, "purchased_at": purchased_at, "rows": [row]}
        elif order["user_id"] != user_id or order["purchased_at"] != purchased_at:
            raise ValueError("Every order must have one user_id and purchased_at timestamp")
        else:
            order["rows"].append(row)

    ordered = sorted(orders.items(), key=lambda item: (item[1]["purchased_at"], item[0]))
    if not ordered:
        raise ValueError("Training evaluation requires at least one distinct order")
    if len(ordered) == 1:
        return purchases, [], None
    train_count = max(1, min(len(ordered) - 1, int(len(ordered) * train_fraction)))
    train_orders = {order_id for order_id, _ in ordered[:train_count]}
    train = [row for row in purchases if str(row["order_id"]) in train_orders]
    test = [row for row in purchases if str(row["order_id"]) not in train_orders]
    boundary = _iso(ordered[train_count][1]["purchased_at"])
    return train, test, boundary


def evaluate_model(
    purchases: list[Document], artifact: Document, catalog_snapshot_at: str, *, k: int = 10,
) -> Document:
    _, test, boundary = chronological_order_split(purchases)
    orders: dict[str, dict[str, Any]] = {}
    for row in purchases:
        order_id = str(row["order_id"])
        order = orders.setdefault(order_id, {
            "user_id": str(row["user_id"]),
            "purchased_at": _parse_time(row["purchased_at"]),
            "products": set(),
        })
        if order["user_id"] != str(row["user_id"]) or order["purchased_at"] != _parse_time(row["purchased_at"]):
            raise ValueError("Every order must have one user_id and purchased_at timestamp")
        order["products"].add(str(row["product_id"]))

    test_order_ids = {str(row["order_id"]) for row in test}
    history: dict[str, list[tuple[datetime, str]]] = defaultdict(list)
    for order in orders.values():
        history[order["user_id"]].extend(
            (order["purchased_at"], product_id) for product_id in order["products"]
        )

    event_metrics = []
    evaluated_users = set()
    unevaluable = 0
    test_orders = sorted(
        ((order_id, orders[order_id]) for order_id in test_order_ids),
        key=lambda item: (item[1]["purchased_at"], item[0]),
    )
    for _, order in test_orders:
        user_id = order["user_id"]
        event_at = order["purchased_at"]
        seeds = sorted({product_id for prior_at, product_id in history[user_id] if prior_at < event_at})
        if not seeds:
            unevaluable += 1
            continue
        relevant = order["products"]
        result = rank_recommendations(artifact, seeds, seeds, k)
        ranked = [item["product_id"] for item in result["items"]]
        hits = [position for position, product_id in enumerate(ranked) if product_id in relevant]
        event_metrics.append({
            "hit_rate": float(bool(hits)),
            "recall": len(hits) / len(relevant),
            "ndcg": _ndcg(hits, len(relevant), k),
        })
        evaluated_users.add(user_id)

    count = len(event_metrics)
    return {
        "evaluation_status": "evaluated" if count else "not_evaluated",
        "metrics": {
            f"hit_rate_at_{k}": _mean([item["hit_rate"] for item in event_metrics]) if count else None,
            f"recall_at_{k}": _mean([item["recall"] for item in event_metrics]) if count else None,
            f"ndcg_at_{k}": _mean([item["ndcg"] for item in event_metrics]) if count else None,
        },
        "split_boundary_at": boundary,
        "train_order_count": len({str(row["order_id"]) for row in purchases}) - len(test_order_ids),
        "test_order_count": len(test_order_ids),
        "evaluated_interactions": count,
        "evaluated_users": len(evaluated_users),
        "unevaluable_interactions": unevaluable,
        "catalog_snapshot_at": _iso(_parse_time(catalog_snapshot_at)),
        "k": k,
    }


def _ndcg(hit_positions: list[int], relevant_count: int, k: int) -> float:
    dcg = sum(1 / log2(position + 2) for position in hit_positions if position < k)
    ideal = sum(1 / log2(position + 2) for position in range(min(relevant_count, k)))
    return dcg / ideal if ideal else 0.0


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def _parse_time(value: str | datetime) -> datetime:
    parsed = value if isinstance(value, datetime) else datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Evaluation timestamps must include a timezone")
    return parsed.astimezone(UTC)


def _iso(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
