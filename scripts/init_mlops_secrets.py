"""Create local secret files once. Existing secrets are never replaced."""
import argparse
import os
from pathlib import Path
import secrets

NAMES = (
    "minio_root_user", "minio_root_password", "mlflow_s3_access_key", "mlflow_s3_secret_key",
    "mlflow_db_password", "mlflow_admin_password", "mlflow_trainer_password",
    "mlflow_release_password", "mlflow_flask_secret",
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", default=".secrets")
    args = parser.parse_args()
    directory = Path(args.directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    for name in NAMES:
        path = directory / name
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        except FileExistsError:
            continue
        with os.fdopen(fd, "w") as stream:
            stream.write(secrets.token_hex(10 if name.endswith(("_user", "_access_key")) else 24))
        # Compose bind-mounted secrets retain host mode. The containing 0700
        # directory protects host access; containers need to read as UID 10001.
        path.chmod(0o644)
    print(f"Secret files prepared in {directory}; values were not printed")


if __name__ == "__main__":
    main()
