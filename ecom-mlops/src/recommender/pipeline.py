"""Application workflows depend on ports, not database/HTTP/tracking implementations."""

from datetime import UTC, datetime

from recommender.domain import Dataset
from recommender.evaluation import evaluate
from recommender.model import ContentModel
from recommender.ports import ExperimentTracker, ModelRepository
from recommender.serialization import fingerprint


def train(
    dataset: Dataset,
    store: ModelRepository,
    version: str,
    *,
    max_features: int = 30_000,
    k: int = 10,
    tracker: ExperimentTracker | None = None,
) -> dict:
    if not 100 <= max_features <= 1_000_000:
        raise ValueError("max_features must be between 100 and 1000000")
    report = evaluate(dataset, k=k, max_features=max_features)
    model = ContentModel.fit(dataset, version, max_features)
    metadata = {
        "dataset_sha256": fingerprint(dataset),
        "captured_at": dataset.captured_at.isoformat(),
        "trained_at": datetime.now(UTC).isoformat(),
        "max_features": max_features,
        "products": len(dataset.products),
        "interactions": len(dataset.interactions),
        "evaluation": report,
    }
    directory = store.save(model, metadata)
    if tracker:
        tracker(directory, metadata)
    return metadata


def promote(store: ModelRepository, version: str, *, allow_unvalidated: bool = False) -> None:
    store.load(version)
    report = store.get_metadata(version)["evaluation"]
    if not allow_unvalidated:
        if report.get("evaluated_users", 0) < 5:
            raise ValueError("Need at least 5 evaluated users; use --allow-unvalidated for demos")
        if report["ndcg_at_k"] <= 0 or report["ndcg_at_k"] < report["baseline_ndcg_at_k"]:
            raise ValueError("Candidate does not meet the popularity baseline quality gate")
    store.promote(version)
