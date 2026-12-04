"""Unit tests for BackendConversationStore and its ChatService/API integration."""

import asyncio
import json
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.application.chat_service import AssistantUnavailable, ChatService, ConversationNotFound
from app.core.config import Settings, get_settings
from app.domain.catalog import SearchProductsArgs
from app.domain.chat import ConversationState
from app.infrastructure.conversation_store import (
    BackendConversationStore,
    ConversationStoreUnavailable,
)
from app.representation.api.v1.v1_routes import router


def _make_settings(**overrides) -> Settings:
    values = {
        "OPENAI_API_KEY": "test-key",
        "OPENAI_MODEL": "test-model",
        "BACKEND_API_URL": "http://backend.test/api/v1",
        "JWT_SECRET": "test-secret-with-at-least-32-bytes-long",
        "AGENT_API_KEY": "internal-agent-key",
        **overrides,
    }
    return Settings(**values)


def _access_token(secret: str, user_id: UUID) -> str:
    return jwt.encode(
        {"sub": str(user_id), "exp": datetime.now(UTC) + timedelta(minutes=5), "type": "access"},
        secret,
        algorithm="HS256",
    )


class _SingleAnswerResponses:
    def __init__(self, answer: str = "Xin chào!"):
        self.answer = answer

    @asynccontextmanager
    async def stream(self, **kwargs):
        del kwargs

        async def final_response():
            return SimpleNamespace(
                output=[],
                output_text=json.dumps({"answer": self.answer, "product_ids": []}),
                status="completed",
                usage=None,
            )

        yield SimpleNamespace(get_final_response=final_response)


class _FailingResponses:
    @asynccontextmanager
    async def stream(self, **kwargs):
        del kwargs
        raise RuntimeError("boom")
        yield  # pragma: no cover


class _EmptyCatalog:
    async def search(self, args):
        del args
        return []


@pytest.mark.parametrize("legacy_backend", ["backend", "sqlite"])
def test_settings_validate_runtime_always_requires_agent_api_key(legacy_backend):
    settings = _make_settings(AGENT_API_KEY="", CONVERSATION_STORE_BACKEND=legacy_backend)
    with pytest.raises(RuntimeError, match="AGENT_API_KEY"):
        settings.validate_runtime()


def test_settings_no_longer_expose_local_conversation_storage():
    assert "CONVERSATION_STORE_BACKEND" not in Settings.model_fields
    assert "CONVERSATION_DB_PATH" not in Settings.model_fields


def test_backend_store_uses_single_atomic_post_for_new_conversation_and_no_write_on_failure():
    async def scenario():
        recorded: list[tuple[str, str, dict[str, str], dict | None]] = []

        async def handler(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content) if request.content else None
            recorded.append((request.method, request.url.path, dict(request.headers), body))
            if request.method == "POST" and request.url.path.endswith("/turns"):
                return httpx.Response(
                    201,
                    json={
                        "id": request.url.path.split("/")[-2],
                        "mode": body["mode"],
                        "message_count": 2,
                        "updated_at": "2026-11-25T07:00:00Z",
                    },
                )
            return httpx.Response(404)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            store = BackendConversationStore(
                client,
                "http://backend.test/api/v1",
                api_key="internal-agent-key",
                max_retries=1,
            )
            service = ChatService(
                _make_settings(),
                SimpleNamespace(responses=_SingleAnswerResponses("Chào bạn!")),
                _EmptyCatalog(),
                store,
            )
            owner_id = uuid4()
            res = await service.send(owner_id, "Xin chào", None, access_token="user-jwt")
            assert res.answer == "Chào bạn!"
            # New conversation performs 0 GETs and 1 atomic POST .../turns
            assert len(recorded) == 1
            method, path, headers, body = recorded[0]
            assert method == "POST"
            assert path == f"/api/v1/assistant/conversations/{res.conversation_id}/turns"
            assert headers["authorization"] == "Bearer user-jwt"
            assert headers["x-agent-api-key"] == "internal-agent-key"
            assert body["expect_existing"] is False
            assert body["user_message"] == "Xin chào"
            assert body["assistant_message"] == "Chào bạn!"
            assert body["telemetry"]["status"] == "ok"
            assert body["telemetry"]["model"] == "test-model"
            assert body["telemetry"]["prompt_version"] == "v2.0"
            assert body["telemetry"]["trace_id"]

            # Failed turn on new conversation writes NO messages, only best-effort error telemetry
            failing_service = ChatService(
                _make_settings(),
                SimpleNamespace(responses=_FailingResponses()),
                _EmptyCatalog(),
                store,
            )
            with pytest.raises(AssistantUnavailable):
                await failing_service.send(owner_id, "Lỗi", None, access_token="user-jwt")
            assert len(recorded) == 2
            err_method, err_path, err_headers, err_body = recorded[1]
            assert err_method == "POST"
            assert err_path == "/api/v1/assistant/telemetry/turns"
            assert err_headers["x-agent-api-key"] == "internal-agent-key"
            assert err_body["status"] == "error"
            assert err_body["error_type"] == "AssistantUnavailable"

    asyncio.run(scenario())


def test_backend_store_loads_context_retries_transient_get_and_handles_missing_conversation():
    async def scenario():
        conv_id = uuid4()
        owner_id = uuid4()
        get_attempts = 0
        posts: list[dict] = []

        async def handler(request: httpx.Request) -> httpx.Response:
            nonlocal get_attempts
            if request.method == "GET" and request.url.path.endswith(f"/{conv_id}/context"):
                get_attempts += 1
                if get_attempts == 1:
                    return httpx.Response(503, json={"detail": "transient"})
                return httpx.Response(
                    200,
                    json={
                        "id": str(conv_id),
                        "mode": "customer",
                        "messages": [
                            {"role": "user", "content": "cũ", "created_at": "2026-11-25T06:00:00Z"},
                            {"role": "assistant", "content": "trả lời cũ", "created_at": "2026-11-25T06:00:01Z"},
                        ],
                        "state": {
                            "filters": {"search": "laptop", "max_price": "20000000"},
                            "result_ids": [],
                        },
                        "created_at": "2026-11-25T06:00:00Z",
                    },
                )
            if request.method == "POST" and request.url.path.endswith(f"/{conv_id}/turns"):
                body = json.loads(request.content)
                posts.append(body)
                return httpx.Response(
                    201,
                    json={
                        "id": str(conv_id),
                        "mode": "customer",
                        "message_count": 4,
                        "updated_at": "2026-11-25T07:00:00Z",
                    },
                )
            return httpx.Response(404)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            store = BackendConversationStore(
                client,
                "http://backend.test/api/v1",
                api_key="internal-agent-key",
                max_retries=1,
            )
            service = ChatService(
                _make_settings(),
                SimpleNamespace(responses=_SingleAnswerResponses("Đã cập nhật.")),
                _EmptyCatalog(),
                store,
            )
            result = await service.send(owner_id, "Tiếp tục", conv_id, access_token="user-jwt")
            assert get_attempts == 2
            assert result.applied_filters["search"] == "laptop"
            assert posts[0]["expect_existing"] is True

            # Missing conversation returns ConversationNotFound
            with pytest.raises(ConversationNotFound):
                await service.send(owner_id, "Không tồn tại", uuid4(), access_token="user-jwt")

    asyncio.run(scenario())


def test_backend_store_falls_back_to_empty_state_on_corrupted_state_json():
    async def scenario():
        conv_id = uuid4()

        async def handler(request: httpx.Request) -> httpx.Response:
            del request
            return httpx.Response(
                200,
                json={
                    "id": str(conv_id),
                    "mode": "customer",
                    "messages": [],
                    "state": {"unknown_legacy_field": 123},
                    "created_at": "2026-11-25T06:00:00Z",
                },
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            store = BackendConversationStore(
                client, "http://backend.test/api/v1", api_key="internal-agent-key",
            )
            loaded = await store.load_context(conv_id, uuid4(), 12, access_token="user-jwt")
            assert loaded is not None
            messages, state = loaded
            assert messages == []
            assert state == ConversationState()

    asyncio.run(scenario())


def test_agent_conversation_routes_forward_user_token_and_map_store_503():
    conv_id = uuid4()
    owner_id = uuid4()
    settings = _make_settings()
    token = _access_token(settings.JWT_SECRET.get_secret_value(), owner_id)
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Agent-API-Key": settings.AGENT_API_KEY.get_secret_value(),
    }

    seen_tokens: list[str | None] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        seen_tokens.append(request.headers.get("authorization"))
        if request.url.path.endswith("/assistant/conversations") and request.method == "GET":
            return httpx.Response(
                200,
                json=[
                    {
                        "id": str(conv_id),
                        "mode": "customer",
                        "title": "Tìm áo",
                        "message_count": 2,
                        "created_at": "2026-11-25T06:00:00Z",
                        "updated_at": "2026-11-25T06:00:01Z",
                    }
                ],
            )
        if request.url.path.endswith(f"/assistant/conversations/{conv_id}") and request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "id": str(conv_id),
                    "mode": "customer",
                    "messages": [{"role": "user", "content": "Tìm áo", "created_at": "2026-11-25T06:00:00Z"}],
                    "applied_filters": {"search": "áo"},
                    "created_at": "2026-11-25T06:00:00Z",
                },
            )
        if request.url.path.endswith(f"/assistant/conversations/{conv_id}") and request.method == "DELETE":
            return httpx.Response(204)
        return httpx.Response(503)

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    store = BackendConversationStore(
        http_client,
        "http://backend.test/api/v1",
        api_key="internal-agent-key",
        max_retries=0,
    )
    service = ChatService(
        settings,
        SimpleNamespace(responses=_SingleAnswerResponses()),
        _EmptyCatalog(),
        store,
    )
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[get_settings] = lambda: settings
    app.state.chat_service = service

    with TestClient(app) as client:
        listed = client.get("/api/v1/chat/conversations", headers=headers)
        assert listed.status_code == 200
        assert listed.json()[0]["id"] == str(conv_id)

        detail = client.get(f"/api/v1/chat/conversations/{conv_id}", headers=headers)
        assert detail.status_code == 200
        assert detail.json()["applied_filters"] == {"search": "áo"}

        deleted = client.delete(f"/api/v1/chat/conversations/{conv_id}", headers=headers)
        assert deleted.status_code == 204

        unavailable = client.delete(f"/api/v1/chat/conversations/{uuid4()}", headers=headers)
        assert unavailable.status_code == 503
        assert unavailable.json() == {"detail": "Conversation storage is temporarily unavailable"}

    assert all(tok == f"Bearer {token}" for tok in seen_tokens)
    asyncio.run(http_client.aclose())


def test_backend_store_raises_unavailable_without_access_token():
    async def scenario():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lambda req: httpx.Response(200))
        ) as client:
            store = BackendConversationStore(
                client, "http://backend.test/api/v1", api_key="internal-agent-key",
            )
            with pytest.raises(ConversationStoreUnavailable):
                await store.save_turn(
                    uuid4(),
                    uuid4(),
                    "hi",
                    "hello",
                    ConversationState(filters=SearchProductsArgs(search="phone")),
                    access_token=None,
                )

    asyncio.run(scenario())
