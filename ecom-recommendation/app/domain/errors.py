"""Business failures independent of HTTP and storage implementations."""

from uuid import UUID


class DatasetNotFound(Exception):
    def __init__(self, dataset_id: UUID):
        self.dataset_id = dataset_id
        super().__init__(f"Dataset {dataset_id} was not found")


class TrainingJobNotFound(Exception):
    def __init__(self, job_id: UUID):
        self.job_id = job_id
        super().__init__(f"Training job {job_id} was not found")


class ModelNotFound(Exception):
    def __init__(self, model_version: str):
        self.model_version = model_version
        super().__init__(f"Model {model_version} was not found")


class ModelArtifactInvalid(Exception):
    def __init__(self, model_version: str):
        self.model_version = model_version
        super().__init__(f"Model {model_version} has an invalid artifact")


class ActiveModelDeletionForbidden(Exception):
    def __init__(self, model_version: str):
        self.model_version = model_version
        super().__init__(f"Active model {model_version} cannot be deleted")


class ActiveModelUnavailable(Exception):
    """No readable and valid active model is configured."""


class StorageUnavailable(Exception):
    """A write required by the use case could not be completed."""
