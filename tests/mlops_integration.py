"""Run against the isolated CI infrastructure, never against a production registry.

Uses synthetic features to exercise the real trainer, registry, S3 proxy and Bento
packager without depending on commerce fixtures. Unit tests cover feature parity.
"""
from datetime import datetime, timedelta
import os
from pathlib import Path
import sys
from unittest.mock import patch
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import mlflow
import pandas as pd

from mlops import risk_training
from mlops.package_model import prepare_release
from shared.features import build_transaction_features
from shared.settings import configure_mlflow_auth


def main():
    if os.environ.get("MLOPS_INTEGRATION_TEST") != "1":
        raise RuntimeError("Set MLOPS_INTEGRATION_TEST=1 only against isolated test infrastructure")
    uri = os.environ["MLFLOW_TRACKING_URI"]
    try:
        urllib.request.urlopen(uri + "/api/2.0/mlflow/experiments/search", timeout=5)
    except urllib.error.HTTPError as exc:
        if exc.code != 401:
            raise
    else:
        raise AssertionError("Unauthenticated tracking access was allowed")
    records = []
    for i in range(200):
        label = i % 2
        event = {"event_time": datetime(2026, 1, 1) + timedelta(hours=i), "quantity": 1,
                 "unit_price": 100000, "total_amount": 100000, "category": "electronics",
                 "payment_method": "e_wallet" if label else "cod", "province": "test"}
        records.append({**build_transaction_features(event), "event_id": f"integration-{i}",
                        "event_time": event["event_time"], "label": label})
    with patch.object(risk_training, "load_training_data", return_value=pd.DataFrame(records)):
        risk_training.main()
    configure_mlflow_auth()
    client = mlflow.MlflowClient()
    versions = client.search_model_versions("name='payment_failure_classifier'")
    version = max(versions, key=lambda value: int(value.version))
    experiment = client.get_experiment_by_name("ecommerce-payment-risk-v2")
    if not experiment.artifact_location.startswith("mlflow-artifacts:"):
        raise AssertionError("Artifacts are not routed through the authenticated proxy")
    os.environ["MLFLOW_TRACKING_USERNAME"] = "releaser"
    os.environ.pop("MLFLOW_TRACKING_PASSWORD", None)
    os.environ["MLFLOW_TRACKING_PASSWORD_FILE"] = str(ROOT / ".secrets/mlflow_release_password")
    release = prepare_release("payment_failure_classifier", version.version, ROOT / "releases")
    (ROOT / "releases/integration-release.txt").write_text(str(release), encoding="utf-8")


if __name__ == "__main__":
    main()
