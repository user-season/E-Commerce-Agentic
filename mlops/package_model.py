"""Resolve a gated registry version once, then create a self-contained Bento release."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import uuid

import bentoml
import bentoml.sklearn
import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd

from model_service.predictor import PredictionRequest, Predictor
from shared.features import FEATURES
from shared.release import validate_metadata
from shared.settings import configure_mlflow_auth

ROOT = Path(__file__).resolve().parents[1]


def prepare_release(name, version, output):
    if sys.version_info[:2] != (3, 11):
        raise RuntimeError("Build releases with Python 3.11, matching the serving image")
    configure_mlflow_auth()
    client = mlflow.MlflowClient()
    registered = client.get_model_version(name, version)
    run = client.get_run(registered.run_id)
    if run.info.status != "FINISHED" or registered.tags.get("quality_gate") != "passed":
        raise ValueError("Registry version must belong to a successful, quality-gated run")
    with tempfile.TemporaryDirectory() as download:
        metadata_path = client.download_artifacts(registered.run_id, "release_metadata.json", download)
        metadata = json.loads(Path(metadata_path).read_text(encoding="utf-8"))
        cases_path = client.download_artifacts(registered.run_id, "smoke_cases.json", download)
        cases = json.loads(Path(cases_path).read_text(encoding="utf-8"))
    validate_metadata(metadata)
    if metadata["model_name"] != name or metadata["mlflow_run_id"] != registered.run_id:
        raise ValueError("Registry and artifact lineage do not match")
    model = mlflow.sklearn.load_model(f"models:/{name}/{version}")
    frame = pd.DataFrame(cases["records"], columns=FEATURES)
    if frame.empty:
        raise ValueError("Release requires smoke test inputs")
    np.testing.assert_allclose(model.predict_proba(frame)[:, list(model.classes_).index(1)], cases["probabilities"], rtol=1e-7, atol=1e-9)
    saved = bentoml.sklearn.save_model(
        name, model, signatures={"predict_proba": {"batchable": False}}, metadata=metadata,
        labels={"mlflow_run_id": registered.run_id, "registry_version": str(version)},
    )
    release_id = f"v{version}-{uuid.uuid4().hex[:12]}"
    manifest = {**metadata, "registered_model_version": str(version), "bento_model_tag": str(saved.tag), "release_id": release_id}
    packaged = Predictor(bentoml.sklearn.load_model(saved.tag), manifest)
    for i, (record, expected) in enumerate(zip(cases["records"], cases["probabilities"], strict=True)):
        result = packaged.predict(PredictionRequest(event_id=f"smoke-{i}", features=record))
        if abs(result["risk_score"] - expected) > 1e-6:
            raise ValueError("Bento serialization changed prediction probabilities")
    output = Path(output).resolve() / release_id
    output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as staging:
        context = Path(staging)
        for directory in ("model_service", "shared"):
            shutil.copytree(ROOT / directory, context / directory, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        requirements = (ROOT / "requirements-ml.txt").read_text() + "\n" + "\n".join(
            line for line in (ROOT / "model_service/requirements.txt").read_text().splitlines() if not line.startswith("-r ")
        )
        (context / "requirements.txt").write_text(requirements, encoding="utf-8")
        code_hash = hashlib.sha256()
        for path in sorted(p for p in context.rglob("*") if p.is_file()):
            code_hash.update(path.relative_to(context).as_posix().encode())
            code_hash.update(path.read_bytes())
        manifest["serving_source_sha256"] = code_hash.hexdigest()
        (context / "release.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        config = {
            "service": "model_service.service:PaymentRiskService", "name": "payment_risk_service",
            "include": ["model_service/**/*.py", "shared/**/*.py", "release.json", "requirements.txt"],
            "models": [str(saved.tag)], "python": {"requirements_txt": "requirements.txt", "lock_packages": True},
            "docker": {"python_version": "3.11"},
        }
        # JSON is valid YAML. A fresh process avoids reusing model_service modules
        # imported from the trainer's checkout instead of this staged build context.
        (context / "bentofile.yaml").write_text(json.dumps(config), encoding="utf-8")
        subprocess.run([sys.executable, "-m", "bentoml", "build", "--version", release_id], cwd=context, check=True)
        bento = bentoml.bentos.get(f"payment_risk_service:{release_id}")
        bentoml.bentos.export_bento(bento.tag, str(output / "model.bento"))
        lockfile = Path(bento.path) / "env" / "python" / "requirements.lock.txt"
        if not lockfile.is_file():
            raise RuntimeError("Bento dependency lock is missing; refusing an unlocked release")
        shutil.copyfile(lockfile, output / "requirements.txt")
    manifest["bento_tag"] = str(bento.tag)
    manifest["bento_sha256"] = hashlib.sha256((output / "model.bento").read_bytes()).hexdigest()
    (output / "release.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (output / "smoke_cases.json").write_text(json.dumps(cases), encoding="utf-8")
    (output / "Dockerfile").write_text(
        "FROM python:3.11-slim-bookworm\n"
        "ENV BENTOML_HOME=/opt/bento BENTOML_DO_NOT_TRACK=True PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 APP_ENV=production\n"
        "WORKDIR /app\nCOPY requirements.txt .\nRUN pip install --no-cache-dir -r requirements.txt\n"
        "COPY model.bento /tmp/model.bento\n"
        "RUN bentoml import /tmp/model.bento && rm /tmp/model.bento && useradd --uid 10001 --create-home bento && chown -R 10001:10001 /opt/bento /app\n"
        "USER 10001:10001\nEXPOSE 8000\n"
        + "CMD " + json.dumps(["bentoml", "serve", str(bento.tag), "--host", "0.0.0.0", "--port", "8000"]) + "\n",
        encoding="utf-8",
    )
    print(f"Prepared release {release_id} at {output}")
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-name", default="payment_failure_classifier")
    parser.add_argument("--version", required=True, type=int)
    parser.add_argument("--output", default="releases")
    args = parser.parse_args()
    if args.version < 1:
        parser.error("--version must be a positive registry version")
    prepare_release(args.model_name, str(args.version), args.output)


if __name__ == "__main__":
    main()
