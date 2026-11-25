import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import main
from app.core.config import Settings
from app.infrastructure.conversation_store import BackendConversationStore


def test_lifespan_uses_configured_openai_api_base(tmp_path, monkeypatch):
    settings = Settings(
        OPENAI_API_BASE="https://gateway.example/v1",
        OPENAI_API_KEY="test-key",
        OPENAI_MODEL="test-model",
        BACKEND_API_URL="http://backend/api/v1",
        JWT_SECRET="test-secret",
        AGENT_API_KEY="test-agent-key",
    )
    openai_client = SimpleNamespace(close=AsyncMock())
    openai_factory = Mock(return_value=openai_client)
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    monkeypatch.setattr(main, "AsyncOpenAI", openai_factory)
    app = FastAPI()

    async def run_lifespan():
        async with main.lifespan(app):
            assert isinstance(app.state.chat_service.store, BackendConversationStore)

    asyncio.run(run_lifespan())

    openai_factory.assert_called_once_with(
        api_key="test-key",
        base_url="https://gateway.example/v1",
        timeout=settings.OPENAI_TIMEOUT_SECONDS,
        max_retries=1,
    )
    openai_client.close.assert_awaited_once()


def test_health_does_not_call_external_services(monkeypatch):
    openai_factory = Mock(side_effect=AssertionError("Health must not call the provider"))
    monkeypatch.setattr(main, "AsyncOpenAI", openai_factory)
    client = TestClient(main.app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    openai_factory.assert_not_called()


def test_lifespan_fails_fast_when_required_settings_missing(monkeypatch):
    monkeypatch.setattr(main, "get_settings", lambda: Settings(OPENAI_API_KEY="", JWT_SECRET=""))

    async def run_lifespan():
        async with main.lifespan(FastAPI()):
            pass

    with pytest.raises(RuntimeError, match="Missing required runtime settings"):
        asyncio.run(run_lifespan())
