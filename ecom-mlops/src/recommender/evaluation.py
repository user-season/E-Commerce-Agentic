"""Temporal warm-user evaluation against popularity using the same candidate catalog."""

import math
from collections import defaultdict

from recommender.domain import Dataset
from recommender.model import ContentModel


def evaluate(dataset: Dataset, *, k: int = 10, max_features: int = 30_000) -> dict:
    if not 1 <= k <= 100:
        raise ValueError("k must be between 1 and 100")
    times = sorted({e.occurred_at for e in dataset.interactions})
    if len(times) < 2:
        return {"evaluated_users": 0, "status": "insufficient_data"}
    cutoff = times[min(len(times) - 1, max(1, int(len(times) * 0.8)))]
    training = tuple(e for e in dataset.interactions if e.occurred_at < cutoff)
    held_out = tuple(e for e in dataset.interactions if e.occurred_at >= cutoff)
    train_data = Dataset(dataset.products, training, cutoff)
    model = ContentModel.fit(train_data, "evaluation", max_features)
    relevant: dict[str, set[str]] = defaultdict(set)
    seen: dict[str, set[str]] = defaultdict(set)
    for event in training:
        seen[event.user_id].add(event.product_id)
    for event in held_out:
        if event.user_id in seen and event.product_id not in seen[event.user_id]:
            relevant[event.user_id].add(event.product_id)
    if not relevant:
        return {"evaluated_users": 0, "status": "insufficient_data", "cutoff": cutoff.isoformat()}
    totals = {
        "recall_at_k": 0.0,
        "ndcg_at_k": 0.0,
        "baseline_recall_at_k": 0.0,
        "baseline_ndcg_at_k": 0.0,
    }
    recommended = set()
    for user, truth in relevant.items():
        for prefix, result in (
            ("", model.recommend(user, k, frozenset(seen[user]))),
            ("baseline_", model.recommend(None, k, frozenset(seen[user]))),
        ):
            hits = [item.product_id in truth for item in result.items]
            totals[prefix + "recall_at_k"] += sum(hits) / len(truth)
            dcg = sum(hit / math.log2(i + 2) for i, hit in enumerate(hits))
            ideal = sum(1 / math.log2(i + 2) for i in range(min(k, len(truth))))
            totals[prefix + "ndcg_at_k"] += dcg / ideal
            if not prefix:
                recommended.update(item.product_id for item in result.items)
    return {
        **{key: value / len(relevant) for key, value in totals.items()},
        "coverage_at_k": len(recommended) / len(dataset.products),
        "evaluated_users": len(relevant),
        "status": "evaluated",
        "k": k,
        "cutoff": cutoff.isoformat(),
        "catalog_policy": "current_snapshot_not_historical_availability",
    }
