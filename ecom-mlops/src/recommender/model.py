"""Sparse content ranking. Memory grows with catalog features, not N squared."""

from collections import defaultdict

import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from recommender.domain import Dataset, RankedItem, Recommendation


class ContentModel:
    def __init__(
        self,
        version: str,
        product_ids: tuple[str, ...],
        features: sparse.csr_matrix,
        popularity: np.ndarray,
        histories: dict[str, dict[str, float]],
    ):
        self.version = version
        self.product_ids = product_ids
        self.features = features
        self.popularity = popularity
        self.histories = histories
        self.index = {pid: i for i, pid in enumerate(product_ids)}

    @classmethod
    def fit(cls, dataset: Dataset, version: str, max_features: int = 30_000) -> "ContentModel":
        if not dataset.products:
            raise ValueError("Cannot train on an empty catalog")
        products = sorted(dataset.products, key=lambda p: p.product_id)
        documents = [
            f"{p.name} {p.name} {p.category} {p.category} {p.brand} {p.description}".strip()
            or "empty"
            for p in products
        ]
        # Character ngrams support Vietnamese without a separate language tokenizer.
        vectorizer = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(2, 4),
            max_features=max_features,
            dtype=np.float32,
            sublinear_tf=True,
        )
        features = vectorizer.fit_transform(documents).tocsr()
        ids = tuple(p.product_id for p in products)
        index = {pid: i for i, pid in enumerate(ids)}
        popularity = np.zeros(len(ids), dtype=np.float64)
        histories: dict[str, dict[str, float]] = defaultdict(dict)
        # Sort makes aggregation deterministic when input event order changes.
        for event in sorted(
            dataset.interactions, key=lambda e: (e.occurred_at, e.user_id, e.product_id, e.weight)
        ):
            if event.product_id not in index:
                continue
            age = max(0.0, (dataset.captured_at - event.occurred_at).total_seconds() / 86400)
            weight = event.weight * (0.5 ** (age / 30.0))
            popularity[index[event.product_id]] += weight
            history = histories[event.user_id]
            history[event.product_id] = history.get(event.product_id, 0.0) + weight
        # Bound profile work per request, keeping strongest recent signals.
        histories = {
            user: dict(sorted(history.items(), key=lambda x: (-x[1], x[0]))[:100])
            for user, history in histories.items()
        }
        if popularity.max() > 0:
            popularity /= popularity.max()
        return cls(version, ids, features, popularity, histories)

    def _rank(
        self,
        scores: np.ndarray,
        limit: int,
        excluded: frozenset[str],
        strategy: str,
    ) -> Recommendation:
        if not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        eligible = np.array([i for i, pid in enumerate(self.product_ids) if pid not in excluded])
        if eligible.size == 0:
            return Recommendation((), strategy, self.version)
        # Partial selection avoids sorting the complete catalog on every request.
        count = min(limit, eligible.size)
        values = scores[eligible]
        threshold = np.partition(values, -count)[-count]
        better = eligible[values > threshold].tolist()
        ties = eligible[values == threshold].tolist()
        selected = better + ties[: count - len(better)]
        selected.sort(key=lambda i: (-float(scores[i]), self.product_ids[i]))
        return Recommendation(
            tuple(RankedItem(self.product_ids[i], float(scores[i])) for i in selected),
            strategy,
            self.version,
        )

    def recommend(
        self,
        user_id: str | None,
        limit: int,
        exclude: frozenset[str] = frozenset(),
    ) -> Recommendation:
        history = self.histories.get(user_id or "", {})
        known = [(self.index[pid], weight) for pid, weight in history.items() if pid in self.index]
        if not known:
            return self._rank(self.popularity, limit, exclude, "popularity")
        indices, weights = zip(*known, strict=True)
        profile = (
            sparse.csr_matrix(np.asarray(weights).reshape(1, -1)) @ self.features[list(indices)]
        )
        profile = normalize(profile)
        similarity = (self.features @ profile.T).toarray().ravel()
        scores = 0.85 * similarity + 0.15 * self.popularity
        return self._rank(scores, limit, exclude | frozenset(history), "content_based")

    def similar(
        self,
        product_id: str,
        limit: int,
        exclude: frozenset[str] = frozenset(),
    ) -> Recommendation:
        if product_id not in self.index:
            raise KeyError(product_id)
        vector = self.features[self.index[product_id]]
        similarity = (self.features @ vector.T).toarray().ravel()
        # Popularity breaks weak content matches without turning scores into probabilities.
        scores = 0.95 * similarity + 0.05 * self.popularity
        return self._rank(scores, limit, exclude | {product_id}, "similar_items")
