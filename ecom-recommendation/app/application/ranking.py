"""Shared scoring logic for online recommendations and offline evaluation."""

import math
from collections import defaultdict
from typing import Any, Literal

from app.application.ports import Document

MAX_EFFECTIVE_LIFT_GAIN = 10.0


def rank_recommendations(
    artifact: Document,
    seed_product_ids: list[str],
    exclude_product_ids: list[str],
    limit: int,
    *,
    mode: Literal["hybrid", "co_purchase_only", "content_only"] = "hybrid",
) -> Document:
    excluded = set(seed_product_ids) | set(exclude_product_ids)
    co_scores: dict[str, float] = defaultdict(float)
    content_scores: dict[str, float] = defaultdict(float)
    use_co = mode in {"hybrid", "co_purchase_only"}
    use_content = mode in {"hybrid", "content_only"}
    for seed in seed_product_ids:
        if use_co:
            for neighbor in artifact["co_purchase_neighbors"].get(seed, []):
                product_id = str(neighbor["product_id"])
                if product_id not in excluded:
                    co_scores[product_id] += _co_purchase_score(neighbor)
        if use_content:
            for neighbor in artifact["content_neighbors"].get(seed, []):
                product_id = str(neighbor["product_id"])
                if product_id not in excluded:
                    content_scores[product_id] += _finite_score(neighbor["similarity"])

    max_co = max(co_scores.values(), default=0.0)
    max_content = max(content_scores.values(), default=0.0)
    has_co_purchase = use_co and max_co > 0
    combined: dict[str, tuple[float, list[str]]] = {}
    for product_id in co_scores.keys() | content_scores.keys():
        co = co_scores[product_id] / max_co if max_co else 0.0
        content = content_scores[product_id] / max_content if max_content else 0.0
        if mode == "co_purchase_only":
            if co <= 0:
                continue
            score = co
        elif mode == "content_only":
            if content <= 0:
                continue
            score = content
        else:
            score = 0.7 * co + 0.3 * content if has_co_purchase else content
        reasons = []
        if use_co and co_scores[product_id] > 0:
            reasons.append("frequently_bought_together")
        if use_content and content_scores[product_id] > 0:
            reasons.append("similar_content")
        combined[product_id] = score, reasons
    ordered = sorted(combined.items(), key=lambda item: (-item[1][0], item[0]))[:limit]
    if mode == "co_purchase_only":
        strategy = "co_purchase_only"
    elif mode == "content_only" or not has_co_purchase:
        strategy = "content_only"
    else:
        strategy = "hybrid"
    return {
        "strategy": strategy,
        "items": [
            {"product_id": product_id, "score": score, "reasons": reasons}
            for product_id, (score, reasons) in ordered
        ],
    }


def _finite_score(value: Any) -> float:
    return max(float(value), 0.0) if isinstance(value, (int, float)) and math.isfinite(value) else 0.0


def _co_purchase_score(neighbor: Document) -> float:
    pair_count = _finite_score(neighbor["pair_count"])
    lift = _finite_score(neighbor["lift"])
    if pair_count <= 0 or lift <= 1.0:
        return 0.0
    return math.log1p(pair_count) * min(lift - 1.0, MAX_EFFECTIVE_LIFT_GAIN)
