import os

import mlflow
import mlflow.sklearn
import pandas as pd
from mlflow.models import infer_signature
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, average_precision_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from mlops.common import dataset_digest, get_connection, source_revision, start_tracking
from shared.features import CATEGORICAL_FEATURES, FEATURES, FEATURE_SCHEMA_VERSION, NUMERIC_FEATURES, build_transaction_features


from shared.risk_training import build_pipeline, evaluate, chronological_split


def load_training_data():
    with get_connection() as conn:
        raw = pd.read_sql_query(
            """SELECT event_id, event_time, quantity, unit_price, total_amount,
                      category, payment_method, province, payment_status
               FROM clean_transaction_events WHERE payment_status IN ('success','failed')
               ORDER BY event_time, event_id""", conn,
        )
    records = []
    for row in raw.to_dict("records"):
        records.append({**build_transaction_features(row), "event_id": row["event_id"],
                        "event_time": row["event_time"], "label": int(row["payment_status"] == "failed")})
    return pd.DataFrame(records)


def main():
    revision = source_revision()
    threshold = float(os.getenv("DECISION_THRESHOLD", "0.5"))
    if not 0 < threshold < 1:
        raise ValueError("DECISION_THRESHOLD must be between 0 and 1")
    name = os.getenv("MODEL_NAME", "payment_failure_classifier")
    df = load_training_data()
    if len(df) < int(os.getenv("MIN_TRAINING_ROWS", "50")):
        raise RuntimeError("Insufficient training data")
    if df.label.nunique() != 2 or df.label.value_counts().min() < 5:
        raise RuntimeError("Need at least five examples of each label")
    train, test = chronological_split(df)
    x_train, x_test = train[FEATURES], test[FEATURES]
    client = start_tracking(os.getenv("MLFLOW_EXPERIMENT_NAME", "ecommerce-payment-risk-v2"))
    with mlflow.start_run() as run:
        model = build_pipeline().fit(x_train, train.label)
        metrics = evaluate(model, x_test, test.label, threshold)
        min_recall = float(os.getenv("MIN_RECALL", "0.40"))
        min_auc = float(os.getenv("MIN_ROC_AUC", "0.55"))
        if not 0 <= min_recall <= 1 or not 0 <= min_auc <= 1:
            raise ValueError("Quality gate thresholds must be between 0 and 1")
        passed = metrics["recall"] >= min_recall and metrics.get("roc_auc", 0) >= min_auc
        metadata = {
            "model_name": name, "mlflow_run_id": run.info.run_id,
            "feature_schema_version": FEATURE_SCHEMA_VERSION, "decision_threshold": threshold,
            "quality_gate_passed": passed, "metrics": metrics, "source_revision": revision,
            "dataset_sha256": dataset_digest(df), "numeric_features": NUMERIC_FEATURES,
            "categorical_features": CATEGORICAL_FEATURES,
            "train_end": str(train.event_time.max()), "test_start": str(test.event_time.min()),
        }
        mlflow.log_params({"algorithm": "logistic_regression", "training_rows": len(train),
                           "holdout_rows": len(test), "decision_threshold": threshold,
                           "min_recall": min_recall, "min_roc_auc": min_auc,
                           "feature_schema_version": FEATURE_SCHEMA_VERSION,
                           "split_strategy": "chronological", "dataset_sha256": metadata["dataset_sha256"]})
        mlflow.set_tags({"source_revision": revision, "quality_gate": "passed" if passed else "failed"})
        mlflow.log_metrics({**metrics, "quality_gate_passed": float(passed)})
        # Preserve failed candidates for diagnosis, but never register them for release.
        info = mlflow.sklearn.log_model(
            model, name="model", input_example=x_test.head(3),
            signature=infer_signature(x_test, model.predict(x_test)),
            pip_requirements=["scikit-learn==1.8.0", "pandas==2.3.3", "numpy==2.2.6", "scipy==1.17.0", "joblib==1.5.3"],
        )
        mlflow.log_dict(metadata, "release_metadata.json")
        mlflow.log_dict({"records": x_test.head(10).to_dict("records"),
                         "probabilities": model.predict_proba(x_test.head(10))[:, 1].tolist()}, "smoke_cases.json")
        if not passed:
            raise RuntimeError(f"Candidate failed quality gate: {metrics}")
        version = mlflow.register_model(info.model_uri, name, await_registration_for=120)
        client.set_model_version_tag(name, version.version, "quality_gate", "passed")
        client.set_model_version_tag(name, version.version, "feature_schema_version", FEATURE_SCHEMA_VERSION)
        mlflow.log_dict({**metadata, "registered_model_version": str(version.version)}, "registered_release.json")
        print(f"Registered {name} version {version.version}; release explicitly after review")


