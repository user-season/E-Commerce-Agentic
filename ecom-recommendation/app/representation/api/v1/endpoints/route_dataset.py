"""Dataset snapshot HTTP endpoints."""

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.application.datasets import (
    DatasetBatchAlreadyExists,
    DatasetBatchesIncomplete,
    DatasetNotReady,
    DatasetProductMappingInvalid,
    Datasets,
    DatasetSnapshotInvalid,
    InvalidDatasetBatchPath,
)
from app.application.parquet_datasets import (
    MAX_PARQUET_BATCH_BYTES,
    PARQUET_CONTENT_TYPE,
    InvalidParquetBatch,
)
from app.domain.errors import DatasetNotFound, StorageUnavailable
from app.representation.api.dependencies import get_datasets
from app.representation.api.v1.dataset_schemas import (
    DatasetCreate,
    DatasetStagingCreate,
)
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


@router.post("/datasets/staging", status_code=status.HTTP_201_CREATED)
def stage_dataset(
    payload: DatasetStagingCreate, datasets: Annotated[Datasets, Depends(get_datasets)],
) -> dict[str, Any]:
    try:
        return datasets.stage(payload.model_dump(mode="json"))
    except StorageUnavailable as exc:
        raise HTTPException(status_code=503, detail={"code": "dataset_storage_unavailable"}) from exc


@router.put("/datasets/{dataset_id}/batches/{kind}/{index}")
async def upload_dataset_batch(
    dataset_id: UUID,
    kind: str,
    index: int,
    request: Request,
    datasets: Annotated[Datasets, Depends(get_datasets)],
) -> dict[str, Any]:
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != PARQUET_CONTENT_TYPE:
        raise HTTPException(status_code=415, detail={"code": "dataset_batch_content_type_invalid"})
    content_length = request.headers.get("content-length")
    if content_length is not None and int(content_length) > MAX_PARQUET_BATCH_BYTES:
        raise HTTPException(status_code=413, detail={"code": "dataset_batch_too_large"})
    payload = bytearray()
    async for chunk in request.stream():
        payload.extend(chunk)
        if len(payload) > MAX_PARQUET_BATCH_BYTES:
            raise HTTPException(status_code=413, detail={"code": "dataset_batch_too_large"})
    try:
        return datasets.upload_batch(dataset_id, kind, index, bytes(payload))
    except DatasetNotFound as exc:
        raise HTTPException(status_code=404, detail={"code": "dataset_not_found"}) from exc
    except InvalidDatasetBatchPath as exc:
        raise HTTPException(status_code=400, detail={"code": "dataset_batch_path_invalid"}) from exc
    except DatasetBatchAlreadyExists as exc:
        raise HTTPException(status_code=409, detail={"code": "dataset_batch_already_exists"}) from exc
    except InvalidParquetBatch as exc:
        raise HTTPException(status_code=422, detail={"code": "dataset_batch_invalid", "message": str(exc)}) from exc
    except StorageUnavailable as exc:
        raise HTTPException(status_code=503, detail={"code": "dataset_storage_unavailable"}) from exc


@router.post("/datasets/{dataset_id}/finalize")
def finalize_dataset(
    dataset_id: UUID, datasets: Annotated[Datasets, Depends(get_datasets)],
) -> dict[str, Any]:
    try:
        return datasets.finalize(dataset_id)
    except DatasetNotFound as exc:
        raise HTTPException(status_code=404, detail={"code": "dataset_not_found"}) from exc
    except DatasetBatchesIncomplete as exc:
        raise HTTPException(status_code=409, detail={"code": "dataset_batches_incomplete"}) from exc
    except DatasetProductMappingInvalid as exc:
        raise HTTPException(status_code=422, detail={"code": "dataset_product_mapping_invalid"}) from exc
    except DatasetSnapshotInvalid as exc:
        raise HTTPException(status_code=422, detail={"code": "dataset_snapshot_invalid"}) from exc
    except StorageUnavailable as exc:
        raise HTTPException(status_code=503, detail={"code": "dataset_storage_unavailable"}) from exc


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
    except DatasetNotReady as exc:
        raise HTTPException(status_code=409, detail={"code": "dataset_not_ready"}) from exc
    except StorageUnavailable as exc:
        raise HTTPException(status_code=503, detail={"code": "dataset_storage_unavailable"}) from exc


@router.delete("/datasets/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(
    dataset_id: UUID, datasets: Annotated[Datasets, Depends(get_datasets)],
) -> None:
    """Delete a persisted dataset snapshot and its stored batches."""
    try:
        datasets.delete(dataset_id)
    except DatasetNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail={"code": "dataset_not_found", "dataset_id": str(exc.dataset_id)},
        ) from exc
    except StorageUnavailable as exc:
        raise HTTPException(status_code=503, detail={"code": "dataset_storage_unavailable"}) from exc
