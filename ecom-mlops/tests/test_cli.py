import json
import os
import subprocess
import sys

from recommender.infrastructure.datasets import save_dataset


def test_cli_train_and_promote(dataset, tmp_path):
    source = tmp_path / "dataset.json"
    models = tmp_path / "models"
    save_dataset(dataset, source)
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("RECOMMENDER_", "MLFLOW_"))
    }

    def run(*args):
        return subprocess.run(
            [sys.executable, "-m", "recommender.cli", *args],
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )

    trained = run(
        "train", "--dataset", str(source), "--version", "cli-v1", "--artifact-dir", str(models)
    )
    assert trained.returncode == 0, trained.stderr
    assert json.loads(trained.stdout)["products"] == 4
    rejected = run("promote", "--version", "cli-v1", "--artifact-dir", str(models))
    assert rejected.returncode == 1
    assert not (models / "champion.json").exists()
    promoted = run(
        "promote", "--version", "cli-v1", "--artifact-dir", str(models), "--allow-unvalidated"
    )
    assert promoted.returncode == 0, promoted.stderr
    assert json.loads((models / "champion.json").read_text())["version"] == "cli-v1"
