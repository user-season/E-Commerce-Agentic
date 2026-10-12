"""Publish forecasts from an explicitly selected, evaluated registry version."""
import argparse
import json
from pathlib import Path
import tempfile

import mlflow
import mlflow.sklearn

from mlops.common import get_connection
from mlops.train_demand_forecast import MODEL_NAME, build_training_frame, load_source_data, build_forecast_rows, persist_forecasts
from shared.settings import configure_mlflow_auth


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", type=int, required=True)
    args = parser.parse_args()
    if args.version < 1:
        parser.error("--version must be positive")
    configure_mlflow_auth()
    client = mlflow.MlflowClient()
    version = client.get_model_version(MODEL_NAME, str(args.version))
    if version.tags.get("quality_gate") != "passed" or client.get_run(version.run_id).info.status != "FINISHED":
        raise ValueError("Forecast model is not approved")
    with tempfile.TemporaryDirectory() as directory:
        metadata = json.loads(Path(client.download_artifacts(version.run_id, "forecast_metadata.json", directory)).read_text())
    if metadata.get("feature_schema_version") != "demand-v2-utc" or metadata.get("quality_gate_passed") is not True:
        raise ValueError("Incompatible forecast artifact")
    if metadata["mlflow_run_id"] != version.run_id or metadata["model_name"] != MODEL_NAME:
        raise ValueError("Forecast lineage mismatch")
    model = mlflow.sklearn.load_model(f"models:/{MODEL_NAME}/{args.version}")
    with get_connection() as conn:
        # One batch per model family at a time; released on transaction completion.
        with conn.cursor() as cursor:
            cursor.execute("SELECT pg_try_advisory_xact_lock(82735001)")
            if not cursor.fetchone()[0]:
                raise RuntimeError("Another forecast batch is running")
        sales, inventory = load_source_data(conn)
        _, histories = build_training_frame(sales, inventory)
        rows = build_forecast_rows(inventory, histories, model, metadata["metrics"], str(args.version))
        persist_forecasts(conn, rows)
    print(f"Published {len(rows)} forecasts from {MODEL_NAME}/{args.version}")


if __name__ == "__main__":
    main()
