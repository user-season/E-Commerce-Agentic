"""Idempotently provision least-privilege tracking and release accounts."""
import os

import mlflow
from mlflow.exceptions import MlflowException
from mlflow.server import get_app_client

from shared.settings import secret


def main():
    uri = os.environ.get("MLFLOW_TRACKING_URI", "http://mlflow:5000")
    os.environ["MLFLOW_TRACKING_USERNAME"] = "mlflow-admin"
    os.environ["MLFLOW_TRACKING_PASSWORD"] = secret("MLFLOW_ADMIN_PASSWORD")
    mlflow.set_tracking_uri(uri)
    auth = get_app_client("basic-auth", tracking_uri=uri)
    client = mlflow.MlflowClient()
    for username_name, password_name in (
        ("MLFLOW_TRAINER_USERNAME", "MLFLOW_TRAINER_PASSWORD"), 
        ("MLFLOW_RELEASE_USERNAME", "MLFLOW_RELEASE_PASSWORD")
    ):
        username = secret(username_name)
        password = secret(password_name)
        try:
            auth.get_user(username)
        except MlflowException as exc:
            if exc.error_code != "RESOURCE_DOES_NOT_EXIST":
                raise
            auth.create_user(username=username, password=password)
        else:
            auth.update_user_password(username=username, password=password)
    for experiment_name, model_name in (
        ("ecommerce-payment-risk-v2", "payment_failure_classifier"),
        ("ecommerce-demand-forecast-v2", "sku_demand_forecaster"),
    ):
        experiment = client.get_experiment_by_name(experiment_name)
        experiment_id = experiment.experiment_id if experiment else client.create_experiment(experiment_name)
        try:
            client.get_registered_model(model_name)
        except MlflowException as exc:
            if exc.error_code != "RESOURCE_DOES_NOT_EXIST":
                raise
            client.create_registered_model(model_name)
        for username, permission in (("trainer", "EDIT"), ("releaser", "READ")):
            try:
                auth.get_experiment_permission(experiment_id=experiment_id, username=username)
            except MlflowException as exc:
                if exc.error_code != "RESOURCE_DOES_NOT_EXIST":
                    raise
                auth.create_experiment_permission(experiment_id=experiment_id, username=username, permission=permission)
            else:
                auth.update_experiment_permission(experiment_id=experiment_id, username=username, permission=permission)
            try:
                auth.get_registered_model_permission(name=model_name, username=username)
            except MlflowException as exc:
                if exc.error_code != "RESOURCE_DOES_NOT_EXIST":
                    raise
                auth.create_registered_model_permission(name=model_name, username=username, permission="EDIT")
            else:
                auth.update_registered_model_permission(name=model_name, username=username, permission="EDIT")
    print("MLflow accounts and permissions configured")


if __name__ == "__main__":
    main()
