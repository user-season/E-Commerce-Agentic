from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from app.api.deps import DB, AdminUser
from app.modules.admin import dataset_extraction_service as service
from app.modules.admin import dataset_schemas
from app.modules.admin.models import DatasetExtractionJob
from app.modules.admin.training_service import validate_dataset_path

router = APIRouter(prefix="/admin/mlops", tags=["Admin MLOps"])


def _read(row: DatasetExtractionJob) -> dataset_schemas.DatasetExtractionRead:
    return dataset_schemas.DatasetExtractionRead.model_validate(row)


@router.post(
    "/dataset-extractions",
    response_model=dataset_schemas.DatasetExtractionRead,
    status_code=202,
)
def create_dataset_extraction(
    payload: dataset_schemas.DatasetExtractionCreate, db: DB, admin: AdminUser
):
    if not service.source_database_url():
        raise HTTPException(
            status_code=503,
            detail="Dataset extraction source database is not configured",
        )
    try:
        row = service.create_extraction_job(db, admin.id, payload.lookback_days)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _read(row)


@router.get(
    "/dataset-extractions",
    response_model=list[dataset_schemas.DatasetExtractionRead],
)
def list_dataset_extractions(
    db: DB,
    admin: AdminUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    return [_read(row) for row in service.list_extraction_jobs(db, page, page_size)]


@router.get("/dataset-extractions/{job_id}/download")
def download_dataset_extraction(job_id: UUID, db: DB, admin: AdminUser):
    row = service.get_extraction_job(db, job_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Dataset extraction job not found")
    if row.status != "succeeded":
        raise HTTPException(status_code=409, detail="Dataset extraction is not complete")
    try:
        snapshot_path = validate_dataset_path(row.dataset_id, service.dataset_root())
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail="Dataset snapshot not found") from exc
    return FileResponse(
        snapshot_path,
        media_type="application/json",
        filename=f"{row.dataset_id}.json",
    )


@router.get(
    "/dataset-extractions/{job_id}",
    response_model=dataset_schemas.DatasetExtractionRead,
)
def get_dataset_extraction(job_id: UUID, db: DB, admin: AdminUser):
    row = service.get_extraction_job(db, job_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Dataset extraction job not found")
    return _read(row)
