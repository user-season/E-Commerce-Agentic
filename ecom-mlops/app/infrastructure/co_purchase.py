"""Co-purchase statistics over deduplicated checkout baskets."""

from collections import Counter, defaultdict
from itertools import combinations

from app.application.ports import Document


def compute_co_purchase(purchases: list[Document]) -> tuple[int, Document]:
    baskets: dict[str, set[str]] = defaultdict(set)
    for row in purchases:
        baskets[str(row["order_id"])].add(str(row["product_id"]))
    item_counts: Counter[str] = Counter()
    pair_counts: Counter[tuple[str, str]] = Counter()
    for basket in baskets.values():
        item_counts.update(basket)
        pair_counts.update(combinations(sorted(basket), 2))
    neighbors: dict[str, list[Document]] = defaultdict(list)
    order_count = len(baskets)
    for (left, right), count in pair_counts.items():
        for source, candidate in ((left, right), (right, left)):
            neighbors[source].append({
                "product_id": candidate,
                "pair_count": count,
                "confidence": count / item_counts[source],
                "lift": count * order_count / (item_counts[source] * item_counts[candidate]),
            })
    return order_count, {
        source: sorted(rows, key=lambda row: (-float(row["lift"]), str(row["product_id"])))
        for source, rows in neighbors.items()
    }
