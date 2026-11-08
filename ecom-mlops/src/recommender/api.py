"""Internal HTTP adapter. Exposes ranking IDs, never authoritative commerce data."""

import logging
import secrets
import time
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from recommender.domain import RankingModel, Recommendation
from recommender.infrastructure.artifacts import ArtifactStore
from recommender.settings import Settings

logger = logging.getLogger("recommender")
security = HTTPBearer(auto_error=False)


class RecommendRequest(BaseModel):
    user_id: UUID | None = None
    placement: Literal["home", "cart", "product"] = "home"
    limit: int = Field(default=20, ge=1, le=100)
    exclude_product_ids: list[UUID] = Field(default_factory=list, max_length=500)


class ItemResponse(BaseModel):
    product_id: UUID
    score: float


class RecommendationResponse(BaseModel):
    request_id: UUID
    model_version: str
    strategy: str
    items: list[ItemResponse]


def create_app(settings: Settings | None = None, model: RankingModel | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.model = model
        app.state.captured_at = None
        if model is None:
            store = ArtifactStore(settings.artifact_dir)
            try:
                loaded = store.load(settings.model_version)
                captured_at = datetime.fromisoformat(
                    store.get_metadata(loaded.version)["captured_at"]
                )
                if captured_at.tzinfo is None:
                    raise ValueError("Snapshot timestamp must have timezone")
                app.state.model = loaded
                app.state.captured_at = captured_at
            except (OSError, ValueError, KeyError, TypeError):
                # Process stays live for diagnosis, but cannot be marked ready or serve rankings.
                logger.error("Model unavailable; train/promote a valid artifact and restart")
        yield
        app.state.model = None

    app = FastAPI(title="E-commerce Recommendation", version="0.1.0", lifespan=lifespan)

    def authorize(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    ) -> None:
        if credentials is None or not secrets.compare_digest(
            credentials.credentials.encode(), settings.api_key.get_secret_value().encode()
        ):
            raise HTTPException(
                401, "Invalid service credentials", headers={"WWW-Authenticate": "Bearer"}
            )

    def get_model() -> RankingModel:
        current = app.state.model
        if current is None:
            raise HTTPException(503, "Model unavailable")
        captured = app.state.captured_at
        if captured and (datetime.now(UTC) - captured).total_seconds() > (
            settings.max_model_age_hours * 3600
        ):
            raise HTTPException(503, "Model snapshot expired")
        return current

    def response(result: Recommendation) -> RecommendationResponse:
        return RecommendationResponse(
            request_id=uuid4(),
            model_version=result.model_version,
            strategy=result.strategy,
            items=[
                ItemResponse(product_id=item.product_id, score=item.score) for item in result.items
            ],
        )

    @app.middleware("http")
    async def log_request(request, call_next):
        started = time.perf_counter()
        result = await call_next(request)
        # Do not log URLs, user IDs, authorization headers or request bodies.
        route = request.scope.get("route")
        logger.info(
            "request route=%s status=%s duration_ms=%.2f",
            getattr(route, "path", "unmatched"),
            result.status_code,
            (time.perf_counter() - started) * 1000,
        )
        return result

    @app.get("/health", tags=["System"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready", tags=["System"])
    def ready() -> dict[str, str]:
        current = get_model()
        return {"status": "ready", "model_version": current.version}

    @app.post(
        "/v1/recommendations",
        response_model=RecommendationResponse,
        dependencies=[Depends(authorize)],
        tags=["Recommendations"],
    )
    def recommend(payload: RecommendRequest):
        current = get_model()
        return response(
            current.recommend(
                str(payload.user_id) if payload.user_id else None,
                payload.limit,
                frozenset(str(pid) for pid in payload.exclude_product_ids),
            )
        )

    @app.get(
        "/v1/products/{product_id}/similar",
        response_model=RecommendationResponse,
        dependencies=[Depends(authorize)],
        tags=["Recommendations"],
    )
    def similar(product_id: UUID, limit: int = Query(default=20, ge=1, le=100)):
        current = get_model()
        try:
            return response(current.similar(str(product_id), limit, frozenset()))
        except KeyError:
            raise HTTPException(404, "Product not present in model snapshot") from None

    return app
