"""Authenticated HTTP transport for training use cases."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.application.ports import ScheduleTraining
from app.application.training import TrainingJobs
from app.domain.errors import DatasetNotFound, StorageUnavailable, TrainingJobNotFound
from app.representation.api.dependencies import (
    get_training_jobs,
    get_training_scheduler,
)
from app.representation.api.v1.schemas import TrainingJobCreate
from app.representation.api.v1.security import require_api_key

router = APIRouter(tags=["training"], dependencies=[Depends(require_api_key)])


@router.post("/training-jobs", status_code=status.HTTP_202_ACCEPTED)
def create_training_job(
    payload: TrainingJobCreate,
    schedule: Annotated[ScheduleTraining | None, Depends(get_training_scheduler)],
    jobs: Annotated[TrainingJobs, Depends(get_training_jobs)],
) -> dict[str, object]:
    try:
        return jobs.submit(payload.dataset_id, schedule)
    except DatasetNotFound as exc:
        raise HTTPException(status_code=404, detail={
            "code": "dataset_not_found", "dataset_id": str(exc.dataset_id),
        }) from exc
    except StorageUnavailable as exc:
        raise HTTPException(status_code=503, detail={"code": "training_storage_unavailable"}) from exc


@router.get("/training-jobs/{job_id}")
def get_training_job(job_id: UUID, jobs: Annotated[TrainingJobs, Depends(get_training_jobs)]) -> dict[str, object]:
    try:
        return jobs.get(job_id)
    except TrainingJobNotFound as exc:
        raise HTTPException(status_code=404, detail={
            "code": "training_job_not_found", "job_id": str(exc.job_id),
        }) from exc
