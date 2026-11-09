from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import AdminUser, DB
from app.modules.admin import training_schemas, training_service
from app.modules.admin.models import TrainingJob

router = APIRouter(prefix="/admin/mlops", tags=["Admin MLOps"])


def _read(row: TrainingJob) -> training_schemas.TrainingJobRead:
    return training_schemas.TrainingJobRead.model_validate(row)


@router.post("/training-jobs", response_model=training_schemas.TrainingJobRead, status_code=202)
def create_training_job(
    payload: training_schemas.TrainingJobCreate, db: DB, admin: AdminUser
):
    try:
        training_service.validate_dataset_path(payload.dataset_id, training_service.dataset_root_from_env())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    try:
        row = training_service.create_training_job(
            db,
            admin.id,
            payload.dataset_id,
            payload.max_features,
            payload.k,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _read(row)


@router.get("/training-jobs", response_model=list[training_schemas.TrainingJobRead])
def list_training_jobs(
    db: DB,
    admin: AdminUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    return [_read(row) for row in training_service.list_training_jobs(db, page, page_size)]


@router.get("/training-jobs/{job_id}", response_model=training_schemas.TrainingJobRead)
def get_training_job(job_id: UUID, db: DB, admin: AdminUser):
    row = training_service.get_training_job(db, job_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Training job not found")
    return _read(row)
