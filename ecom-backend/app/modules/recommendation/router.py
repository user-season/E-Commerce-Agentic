"""Admin recommendation operations and authenticated customer recommendation proxy."""

from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query
from pydantic import ValidationError

from app.api.deps import DB, AdminUser, CurrentUser
from app.core.config import get_settings
from app.modules.recommendation.client import RecommendationClient, RecommendationServiceError
from app.modules.recommendation.models import DatasetExtractionJob, TrainingJob
from app.modules.recommendation.recommendation_service import (
    recommend_for_items,
    recommend_for_user,
)
from app.modules.recommendation.repository import (
    active_training_jobs_for_dataset,
    delete_extraction_job,
    extraction_jobs_for_user,
    get_extraction_job,
    get_training_job,
    training_jobs_for_user,
)
from app.modules.recommendation.schemas import (
    ActiveDeploymentRead,
    DatasetExtractionCreate,
    ItemRecommendationRequest,
    RecommendationJobRead,
    ModelActivationRequest,
    ModelSummary,
    RecommendationResponse,
    TrainingJobCreate,
)
from app.modules.recommendation.service import (
    run_extraction_job,
    run_training_job,
    sync_training_job,
)

router = APIRouter(prefix="/admin/recommendation", tags=["Recommendation administration"])
customer_router = APIRouter(prefix="/recommendations", tags=["Recommendations"])


@router.post("/dataset-extractions", status_code=202, response_model=RecommendationJobRead)
def create_dataset_extraction(
    payload: DatasetExtractionCreate,
    background_tasks: BackgroundTasks,
    db: DB,
    admin: AdminUser,
) -> RecommendationJobRead:
    job = DatasetExtractionJob(
        requested_by=admin.id,
        dataset_id=f"pending-{uuid4()}",
        lookback_days=payload.lookback_days,
        status="queued",
        stage="queued",
        events=[],
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    background_tasks.add_task(run_extraction_job, job.id)
    return RecommendationJobRead.from_orm_job(job)


@router.get("/dataset-extractions", response_model=list[RecommendationJobRead])
def list_dataset_extractions(
    db: DB,
    admin: AdminUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[RecommendationJobRead]:
    return [
        RecommendationJobRead.from_orm_job(job)
        for job in extraction_jobs_for_user(db, admin.id, limit=limit)
    ]


@router.get("/dataset-extractions/{job_id}", response_model=RecommendationJobRead)
def read_dataset_extraction(job_id: UUID, db: DB, admin: AdminUser) -> RecommendationJobRead:
    job = get_extraction_job(db, job_id)
    if job is None or job.requested_by != admin.id:
        raise HTTPException(status_code=404, detail={"code": "dataset_extraction_job_not_found"})
    return RecommendationJobRead.from_orm_job(job)


@router.delete("/dataset-extractions/{job_id}", status_code=204)
def delete_dataset_extraction(job_id: UUID, db: DB, admin: AdminUser) -> None:
    job = get_extraction_job(db, job_id)
    if job is None or job.requested_by != admin.id:
        raise HTTPException(status_code=404, detail={"code": "dataset_extraction_job_not_found"})
    if job.status in {"queued", "running"}:
        raise HTTPException(status_code=409, detail={"code": "dataset_extraction_job_active"})

    remote_dataset_id: str | None = None
    try:
        UUID(job.dataset_id)
        remote_dataset_id = job.dataset_id
    except ValueError:
        remote_dataset_id = None

    if remote_dataset_id is not None:
        active_training_jobs = active_training_jobs_for_dataset(db, remote_dataset_id)
        for training_job in active_training_jobs:
            if training_job.worker_id and training_job.status in {"queued", "running"}:
                sync_training_job(db, training_job)
        if any(training_job.status in {"queued", "running"} for training_job in active_training_jobs):
            raise HTTPException(status_code=409, detail={"code": "dataset_in_use_by_training_job"})
        try:
            RecommendationClient().delete_dataset(remote_dataset_id)
        except RecommendationServiceError as exc:
            if "HTTP 404" not in str(exc):
                raise HTTPException(
                    status_code=503, detail={"code": "recommendation_unavailable"}
                ) from exc

    delete_extraction_job(db, job)


@router.post("/training-jobs", status_code=202, response_model=RecommendationJobRead)
def create_training_job(
    payload: TrainingJobCreate,
    background_tasks: BackgroundTasks,
    db: DB,
    admin: AdminUser,
) -> RecommendationJobRead:
    try:
        if not get_settings().RECOMMENDATION_API_KEY.get_secret_value():
            raise RecommendationServiceError("Recommendation integration is not configured")
    except RecommendationServiceError as exc:
        raise HTTPException(status_code=503, detail={"code": "recommendation_unavailable"}) from exc

    job = TrainingJob(
        requested_by=admin.id,
        dataset_id=str(payload.dataset_id),
        max_features=1,
        k=10,
        status="queued",
        stage="queued",
        events=[],
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    background_tasks.add_task(run_training_job, job.id)
    return RecommendationJobRead.from_orm_job(job)


@router.get("/training-jobs", response_model=list[RecommendationJobRead])
def list_training_jobs(
    db: DB,
    admin: AdminUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[RecommendationJobRead]:
    jobs = training_jobs_for_user(db, admin.id, limit=limit)
    for job in jobs:
        if job.worker_id and job.status in {"queued", "running"}:
            sync_training_job(db, job)
    return [RecommendationJobRead.from_orm_job(job) for job in jobs]


@router.get("/training-jobs/{job_id}", response_model=RecommendationJobRead)
def read_training_job(
    job_id: UUID,
    db: DB,
    admin: AdminUser,
) -> RecommendationJobRead:
    job = get_training_job(db, job_id)
    if job is None or job.requested_by != admin.id:
        raise HTTPException(status_code=404, detail={"code": "training_job_not_found"})
    if job.worker_id and job.status in {"queued", "running"}:
        sync_training_job(db, job)
    return RecommendationJobRead.from_orm_job(job)


@router.get("/models", response_model=list[ModelSummary])
def list_models(admin: AdminUser) -> list[ModelSummary]:
    try:
        models = RecommendationClient().list_models()
        return [ModelSummary.model_validate(model) for model in models]
    except RecommendationServiceError as exc:
        raise HTTPException(status_code=503, detail={"code": "recommendation_unavailable"}) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=502, detail={"code": "recommendation_invalid_response"}) from exc


@router.get("/models/{model_version}", response_model=ModelSummary)
def read_model(model_version: str, admin: AdminUser) -> ModelSummary:
    try:
        result = RecommendationClient().get_model(model_version)
        return ModelSummary.model_validate(result)
    except RecommendationServiceError as exc:
        status_code = 404 if "HTTP 404" in str(exc) else 503
        code = "model_not_found" if status_code == 404 else "recommendation_unavailable"
        raise HTTPException(status_code=status_code, detail={"code": code}) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=502, detail={"code": "recommendation_invalid_response"}) from exc


@router.delete("/models/{model_version}", status_code=204)
def delete_model(model_version: str, admin: AdminUser) -> None:
    try:
        RecommendationClient().delete_model(model_version)
    except RecommendationServiceError as exc:
        message = str(exc)
        if "HTTP 404" in message or "Invalid Recommendation model version" in message:
            raise HTTPException(status_code=404, detail={"code": "model_not_found"}) from exc
        if "HTTP 409" in message or "model_currently_active" in message:
            raise HTTPException(status_code=409, detail={"code": "model_currently_active"}) from exc
        raise HTTPException(status_code=503, detail={"code": "recommendation_unavailable"}) from exc


@router.get("/deployments/active", response_model=ActiveDeploymentRead)
def read_active_model(admin: AdminUser) -> ActiveDeploymentRead:
    try:
        return ActiveDeploymentRead.model_validate(RecommendationClient().get_active_model())
    except RecommendationServiceError as exc:
        if "active_model_not_found" in str(exc):
            raise HTTPException(status_code=404, detail={"code": "active_model_not_found"}) from exc
        raise HTTPException(status_code=503, detail={"code": "recommendation_unavailable"}) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=502, detail={"code": "recommendation_invalid_response"}) from exc


@router.put("/deployments/active", response_model=ActiveDeploymentRead)
def activate_model(payload: ModelActivationRequest, admin: AdminUser) -> ActiveDeploymentRead:
    try:
        result = RecommendationClient().activate_model(payload.model_version)
        return ActiveDeploymentRead.model_validate(result)
    except RecommendationServiceError as exc:
        message = str(exc)
        if "HTTP 404" in message:
            raise HTTPException(status_code=404, detail={"code": "model_not_found"}) from exc
        if "model_artifact_invalid" in message:
            raise HTTPException(status_code=422, detail={"code": "model_artifact_invalid"}) from exc
        raise HTTPException(status_code=503, detail={"code": "recommendation_unavailable"}) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=502, detail={"code": "recommendation_invalid_response"}) from exc


@customer_router.get("/customer/me", response_model=RecommendationResponse)
def get_my_recommendations(
    db: DB,
    user: CurrentUser,
    exclude_product_ids: Annotated[list[UUID] | None, Query(max_length=500)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
) -> RecommendationResponse:
    try:
        result = recommend_for_user(
            db,
            user.id,
            exclude_product_ids=exclude_product_ids or [],
            limit=limit,
        )
        return RecommendationResponse.model_validate(result)
    except ValidationError as exc:
        raise HTTPException(status_code=502, detail={"code": "recommendation_invalid_response"}) from exc


@customer_router.get("/products/{product_id}", response_model=RecommendationResponse)
def get_product_recommendations(
    product_id: UUID,
    db: DB,
    limit: Annotated[int, Query(ge=1, le=50)] = 8,
) -> RecommendationResponse:
    try:
        result = recommend_for_items(db, [product_id], limit=limit)
        return RecommendationResponse.model_validate(result)
    except ValidationError as exc:
        raise HTTPException(status_code=502, detail={"code": "recommendation_invalid_response"}) from exc


@customer_router.post("/items", response_model=RecommendationResponse)
def post_item_recommendations(
    payload: ItemRecommendationRequest,
    db: DB,
) -> RecommendationResponse:
    try:
        result = recommend_for_items(
            db,
            payload.seed_product_ids,
            exclude_product_ids=payload.exclude_product_ids,
            limit=payload.limit,
        )
        return RecommendationResponse.model_validate(result)
    except ValidationError as exc:
        raise HTTPException(status_code=502, detail={"code": "recommendation_invalid_response"}) from exc


