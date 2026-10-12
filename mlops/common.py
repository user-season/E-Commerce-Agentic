import hashlib
import os
import time

import mlflow
import psycopg2

from shared.settings import configure_mlflow_auth, secret


def get_connection():
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"), port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "ecommerce_streaming"),
        user=os.getenv("POSTGRES_USER", "app"), password=secret("POSTGRES_PASSWORD", "app"),
        connect_timeout=10, options="-c timezone=UTC -c statement_timeout=120000",
    )


def start_tracking(experiment):
    configure_mlflow_auth()
    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "http://mlflow:5000"))
    client = mlflow.MlflowClient()
    for attempt in range(12):
        try:
            client.search_experiments(max_results=1)
            break
        except Exception:
            if attempt == 11:
                raise
            time.sleep(5)
    mlflow.set_experiment(experiment)
    return client


def dataset_digest(frame):
    return hashlib.sha256(frame.to_csv(index=False).encode()).hexdigest()


def source_revision():
    revision = os.environ.get("SOURCE_REVISION", "").strip()
    if not revision or revision in {"unknown", "development"}:
        raise RuntimeError("Set SOURCE_REVISION to the reviewed source commit or source archive SHA256")
    return revision
