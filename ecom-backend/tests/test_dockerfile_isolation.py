from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent


def test_backend_dockerfile_does_not_depend_on_recommendation_service():
    dockerfile = (BACKEND_ROOT / "Dockerfile").read_text(encoding="utf-8")
    lower = dockerfile.lower()

    assert "ecom-recommendation" not in lower
    assert "ecom-mlops" not in lower
    assert "/var/lib/ecom" not in dockerfile

    stages = dockerfile.split("FROM ")
    assert len(stages) >= 3, "Dockerfile should use a multi-stage build"
    runtime_stage = stages[-1]
    assert "build-essential" not in runtime_stage
    assert "libpq-dev" not in runtime_stage
    assert "USER appuser" in runtime_stage


def test_backend_dockerignore_excludes_local_dev_artifacts():
    dockerignore = (BACKEND_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    entries = {line.strip() for line in dockerignore if line.strip() and not line.startswith("#")}

    assert ".env" in entries
    assert ".venv" in entries
    assert "tests" in entries


def test_compose_uses_isolated_backend_build_context():
    compose_path = REPO_ROOT / "docker-compose.yml"
    if not compose_path.exists():
        return

    compose = compose_path.read_text(encoding="utf-8")
    backend_section = compose.split("\n  backend:\n", maxsplit=1)[1].split("\n\n", maxsplit=1)[0]

    assert "context: ./ecom-backend" in backend_section
    assert "dockerfile: ecom-backend/Dockerfile" not in backend_section
