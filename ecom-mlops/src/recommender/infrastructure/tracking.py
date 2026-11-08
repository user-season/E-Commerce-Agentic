"""Optional experiment tracking; serving never depends on MLflow availability."""

from pathlib import Path


def track_training(tracking_uri: str, directory: Path, metadata: dict) -> str:
    import mlflow

    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment("ecom-recommendation")
    with mlflow.start_run(run_name=directory.name) as run:
        mlflow.log_params(
            {key: metadata[key] for key in ("max_features", "products", "interactions")}
        )
        mlflow.set_tags(
            {
                "model_version": directory.name,
                "dataset_sha256": metadata["dataset_sha256"],
                "snapshot_at": metadata["captured_at"],
                "evaluation_status": metadata["evaluation"]["status"],
            }
        )
        mlflow.log_metrics(
            {
                key: value
                for key, value in metadata["evaluation"].items()
                if isinstance(value, (int, float))
            }
        )
        mlflow.log_artifacts(str(directory), artifact_path="model")
        return run.info.run_id
