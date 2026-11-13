"""Dataset snapshot HTTP endpoints."""

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.application.datasets import Datasets
from app.domain.errors import DatasetNotFound, StorageUnavailable
from app.representation.api.dependencies import get_datasets
from app.representation.api.v1.dataset_schemas import DatasetCreate
from app.representation.api.v1.security import require_api_key

router = APIRouter(tags=["datasets"], dependencies=[Depends(require_api_key)])


@router.post("/datasets", status_code=status.HTTP_201_CREATED)
def create_dataset(
    payload: DatasetCreate, datasets: Annotated[Datasets, Depends(get_datasets)],
) -> dict[str, Any]:
    """Validate and persist a controlled backend-exported dataset snapshot."""
    try:
        return datasets.create(payload.model_dump(mode="json"))
    except StorageUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail={"status": "not_configured", "code": "dataset_storage_unavailable"},
        ) from exc


@router.get("/datasets/{dataset_id}")
def get_dataset(
    dataset_id: UUID, datasets: Annotated[Datasets, Depends(get_datasets)],
) -> dict[str, Any]:
    """Return persisted snapshot data and metadata."""
    try:
        return datasets.get(dataset_id)
    except DatasetNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail={"code": "dataset_not_found", "dataset_id": str(exc.dataset_id)},
        ) from exc
