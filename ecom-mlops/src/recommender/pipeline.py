"""Application workflows depend on ports, not database/HTTP/tracking implementations."""

from collections.abc import Callable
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
    progress: Callable[[str, str, dict | str | None], None] | None = None,
) -> dict:
    if not 100 <= max_features <= 1_000_000:
        raise ValueError("max_features must be between 100 and 1000000")

    def stage(name: str, status: str, detail: dict | str | None = None) -> None:
        if progress is not None:
            progress(name, status, detail)

    stage("evaluate", "running")
    try:
        report = evaluate(dataset, k=k, max_features=max_features)
    except Exception as exc:
        stage("evaluate", "failed", str(exc))
        raise
    stage("evaluate", "completed", {"evaluation": report})

    stage("fit", "running")
    try:
        model = ContentModel.fit(dataset, version, max_features)
    except Exception as exc:
        stage("fit", "failed", str(exc))
        raise
    stage("fit", "completed")

    metadata = {
        "dataset_sha256": fingerprint(dataset),
        "captured_at": dataset.captured_at.isoformat(),
        "trained_at": datetime.now(UTC).isoformat(),
        "max_features": max_features,
        "products": len(dataset.products),
        "interactions": len(dataset.interactions),
        "evaluation": report,
    }
    stage("save_artifact", "running")
    try:
        directory = store.save(model, metadata)
    except Exception as exc:
        stage("save_artifact", "failed", str(exc))
        raise
    stage("save_artifact", "completed", {"model_version": version})

    if tracker:
        stage("track_run", "running")
        try:
            tracker(directory, metadata)
        except Exception as exc:
            stage("track_run", "failed", str(exc))
            raise
        stage("track_run", "completed")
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
