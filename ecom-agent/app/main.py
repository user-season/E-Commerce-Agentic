from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from openai import AsyncOpenAI

from app.application.actions.executor import ActionExecutor
from app.application.agent_profiles import build_default_profile_registry
from app.application.chat_service import ChatService
from app.application.middlewares import build_default_middlewares
from app.application.summarizer import ConversationSummarizer
from app.core.config import get_settings
from app.infrastructure.backend.actions import BackendActionsClient
from app.infrastructure.catalog_client import CatalogClient
from app.infrastructure.conversation_store import BackendConversationStore
from app.infrastructure.feedback_client import BackendFeedbackClient
from app.infrastructure.llm_gateway import OpenAIResponsesGateway
from app.infrastructure.telemetry import (
    CompositeTraceExporter,
    JsonlTraceExporter,
    LoggingTraceExporter,
    TraceExporter,
)
from app.representation.api.v1.v1_routes import router as v1_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.validate_runtime()
    http_client = httpx.AsyncClient(timeout=settings.BACKEND_TIMEOUT_SECONDS)
    openai_client = AsyncOpenAI(
        api_key=settings.OPENAI_API_KEY.get_secret_value(),
        base_url=settings.OPENAI_API_BASE or None,
        timeout=settings.OPENAI_TIMEOUT_SECONDS,
        max_retries=1,
    )
    store = BackendConversationStore(
        http_client,
        settings.BACKEND_API_URL,
        api_key=settings.AGENT_API_KEY.get_secret_value(),
        max_retries=settings.BACKEND_MAX_RETRIES,
    )
    exporters: list[TraceExporter] = [LoggingTraceExporter()]
    if settings.TRACE_LOG_PATH is not None:
        exporters.append(
            JsonlTraceExporter(
                settings.TRACE_LOG_PATH,
                include_tool_payloads=settings.TRACE_INCLUDE_TOOL_PAYLOADS,
            )
        )
    trace_exporter: TraceExporter = (
        exporters[0] if len(exporters) == 1 else CompositeTraceExporter(exporters)
    )
    llm_gateway = OpenAIResponsesGateway(
        openai_client,
        max_retries=settings.OPENAI_MAX_RETRIES,
        fallback_model=settings.OPENAI_FALLBACK_MODEL or None,
    )
    app.state.chat_service = ChatService(
        settings=settings,
        openai=openai_client,
        llm=llm_gateway,
        catalog=CatalogClient(
            http_client,
            settings.BACKEND_API_URL,
            max_retries=settings.BACKEND_MAX_RETRIES,
            metadata_cache_ttl=settings.METADATA_CACHE_TTL_SECONDS,
        ),
        store=store,
        trace_exporter=trace_exporter,
        profile_registry=build_default_profile_registry(include_action_proposals=True),
        middlewares=build_default_middlewares(),
        enable_intent_routing=settings.ENABLE_INTENT_ROUTING,
        summarizer=ConversationSummarizer(
            llm_gateway,
            model=settings.OPENAI_FALLBACK_MODEL or settings.OPENAI_MODEL,
            keep_recent=settings.SUMMARY_KEEP_RECENT,
            batch_size=settings.SUMMARY_BATCH_SIZE,
        ),
    )
    app.state.action_executor = ActionExecutor(
        BackendActionsClient(http_client, settings.BACKEND_API_URL)
    )
    app.state.feedback_client = BackendFeedbackClient(
        http_client, settings.BACKEND_API_URL
    )
    try:
        yield
    finally:
        await openai_client.close()
        await http_client.aclose()


app = FastAPI(title="E-Commerce Assistant", version="1.0.0", lifespan=lifespan)
app.include_router(v1_router, prefix="/api/v1")


@app.get("/health", tags=["System"])
def health() -> dict[str, str]:
    return {"status": "ok"}
