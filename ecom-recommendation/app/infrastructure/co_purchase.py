"""Co-purchase statistics over deduplicated checkout baskets."""

import math
from collections import Counter, defaultdict
from itertools import combinations

from app.application.ports import Document

DEFAULT_MAX_NEIGHBORS = 100
DEFAULT_MAX_BASKET_SIZE = 100
DEFAULT_MIN_PAIR_COUNT = 1
MAX_EFFECTIVE_LIFT_GAIN = 10.0


def compute_co_purchase(
    purchases: list[Document],
    *,
    max_neighbors: int = DEFAULT_MAX_NEIGHBORS,
    max_basket_size: int = DEFAULT_MAX_BASKET_SIZE,
    min_pair_count: int = DEFAULT_MIN_PAIR_COUNT,
) -> tuple[int, Document]:
    if max_neighbors < 0:
        raise ValueError("max_neighbors must be non-negative")
    if max_basket_size < 1:
        raise ValueError("max_basket_size must be positive")
    if min_pair_count < 1:
        raise ValueError("min_pair_count must be positive")

    baskets: dict[str, set[str]] = defaultdict(set)
    for row in purchases:
        basket = baskets[str(row["order_id"])]
        basket.add(str(row["product_id"]))
        if len(basket) > max_basket_size:
            raise ValueError("basket exceeds maximum size")
    item_counts: Counter[str] = Counter()
    pair_counts: Counter[tuple[str, str]] = Counter()
    for basket in baskets.values():
        item_counts.update(basket)
        pair_counts.update(combinations(sorted(basket), 2))
    neighbors: dict[str, list[Document]] = defaultdict(list)
    order_count = len(baskets)
    for (left, right), count in pair_counts.items():
        if count < min_pair_count:
            continue
        for source, candidate in ((left, right), (right, left)):
            neighbors[source].append({
                "product_id": candidate,
                "pair_count": count,
                "confidence": count / item_counts[source],
                "lift": count * order_count / (item_counts[source] * item_counts[candidate]),
            })
    return order_count, {
        source: sorted(
            rows,
            key=lambda row: (
                -(math.log1p(float(row["pair_count"])) * min(max(float(row["lift"]) - 1.0, 0.0), MAX_EFFECTIVE_LIFT_GAIN)),
                -float(row["lift"]),
                str(row["product_id"]),
            ),
        )[:max_neighbors]
        for source, rows in neighbors.items()
    }
