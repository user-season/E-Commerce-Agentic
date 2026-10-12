import os
from pathlib import Path


# def secret(name: str, default: str | None = None) -> str:
#     """Support Docker/Kubernetes mounted secrets without putting them in images."""
#     filename = os.getenv(f"{name}_FILE")
#     value = Path(filename).read_text(encoding="utf-8").strip() if filename else os.getenv(name, default)
#     if not value:
#         raise RuntimeError(f"Missing {name} or {name}_FILE")
#     return value

def secret(name, default=None):
    file_var = os.getenv(f"{name}_FILE")

    if file_var:
        return Path(file_var).read_text(encoding="utf-8").strip()

    value = os.getenv(name)

    if value is not None:
        return value.strip()

    return default


def configure_mlflow_auth() -> None:
    for name in ("MLFLOW_TRACKING_USERNAME", "MLFLOW_TRACKING_PASSWORD"):
        if os.getenv(name) or os.getenv(f"{name}_FILE"):
            os.environ[name] = secret(name)
