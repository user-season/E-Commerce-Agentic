"""Update the registry alias only after the deployed immutable release passes checks."""
import argparse
import mlflow

from mlops.smoke import verify
from shared.settings import configure_mlflow_auth


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--release", required=True)
    parser.add_argument("--url", default="http://localhost:8000")
    args = parser.parse_args()
    manifest = verify(args.url, args.release)
    configure_mlflow_auth()
    client = mlflow.MlflowClient()
    name, version = manifest["model_name"], str(manifest["registered_model_version"])
    registered = client.get_model_version(name, version)
    if registered.run_id != manifest["mlflow_run_id"] or registered.tags.get("quality_gate") != "passed":
        raise ValueError("Registry lineage changed or model is no longer approved")
    client.set_registered_model_alias(name, "champion", version)
    client.set_model_version_tag(name, version, "last_verified_release", manifest["release_id"])
    print(f"champion now points to {name}/{version}; serving image was not changed")


if __name__ == "__main__":
    main()
