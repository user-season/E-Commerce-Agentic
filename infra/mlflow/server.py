import configparser
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

from shared.settings import secret


def get_backend_uri() -> str:
    user = secret("MLFLOW_DB_USER") if secret("MLFLOW_DB_USER") else "mlflow"
    password = quote(secret("MLFLOW_DB_PASSWORD"), safe="")
    host = os.getenv("MLFLOW_DB_HOST", "mlflow-db")
    port = os.getenv("MLFLOW_DB_PORT", "5432")
    db_name = quote(secret("MLFLOW_DB_NAME"), safe="")
    return f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{db_name}"


def main():
    backend_uri = get_backend_uri()

    password = quote(secret("MLFLOW_DB_PASSWORD"), safe="")
    auth_backend = (
        f"postgresql+psycopg2://mlflow:{password}"
        f"@mlflow-db:5432/mlflow_auth"
    )

    if "--migrate" in sys.argv:
        subprocess.run(
            ["mlflow", "db", "upgrade", backend_uri],
            check=True,
        )
        return

    config = configparser.ConfigParser(
        interpolation=None
    )

    config["mlflow"] = {
        "default_permission": "NO_PERMISSIONS",
        "database_uri": auth_backend,
        "admin_username": secret("MLFLOW_ADMIN_USER"),
        "admin_password": secret("MLFLOW_ADMIN_PASSWORD"),
        "authorization_function":
            "mlflow.server.auth:authenticate_request_basic_auth",
    }

    path = Path("/tmp/mlflow-auth.ini")

    with path.open("w") as stream:
        config.write(stream)

    path.chmod(0o600)

    os.environ.update({
        "MLFLOW_AUTH_CONFIG_PATH": str(path),
        "MLFLOW_FLASK_SERVER_SECRET_KEY":
            secret("MLFLOW_FLASK_SECRET"),
    })

    os.execvp("mlflow", [
        "mlflow",
        "server",
        "--app-name", "basic-auth",
        "--host", "0.0.0.0",
        "--port", "5000",
        "--backend-store-uri", backend_uri,
        "--serve-artifacts",
        "--artifacts-destination", "s3://mlflow-artifacts",
        "--allowed-hosts",
        os.getenv(
            "MLFLOW_ALLOWED_HOSTS",
            "mlflow:5000,localhost:5000,127.0.0.1:5000"
        ),
    ])


if __name__ == "__main__":
    main()