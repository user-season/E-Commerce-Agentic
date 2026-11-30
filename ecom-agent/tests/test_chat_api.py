from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import jwt
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.application.chat_service import AssistantUnavailable
from app.core.config import Settings, get_settings
from app.domain.chat import ChatResponse
from app.representation.api.v1.v1_routes import router


def _make_app(service, **setting_overrides):
    settings = Settings(**{
        "OPENAI_API_KEY": "test-key",
        "JWT_SECRET": "test-secret-with-at-least-32-bytes-long",
        **setting_overrides,
    })
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[get_settings] = lambda: settings
    app.state.chat_service = service
    return app, settings.JWT_SECRET.get_secret_value()


def _access_token(secret: str, user_id=None, token_type: str = "access") -> str:
    return jwt.encode(
        {
            "sub": str(user_id or uuid4()),
            "exp": datetime.now(UTC) + timedelta(minutes=5),
            "type": token_type,
        },
        secret,
        algorithm="HS256",
    )


def test_chat_endpoint_requires_valid_backend_access_token():
    app, secret = _make_app(SimpleNamespace())

    with TestClient(app) as client:
        assert client.post("/api/v1/chat/messages", json={"message": "hi"}).status_code == 401
        token = _access_token(secret, token_type="refresh")
        response = client.post(
            "/api/v1/chat/messages",
            json={"message": "hi"},
            headers={"Authorization": f"Bearer {token}"},
        )
    assert response.status_code == 401


def test_chat_endpoint_rejects_unconfigured_jwt_secret():
    app, _ = _make_app(SimpleNamespace(), JWT_SECRET="")

    with TestClient(app) as client:
        token = _access_token("some-client-token-secret-32-bytes")
        response = client.post(
            "/api/v1/chat/messages",
            json={"message": "hi"},
            headers={"Authorization": f"Bearer {token}"},
        )
    assert response.status_code == 503


def test_chat_endpoint_passes_authenticated_request_to_service():
    conversation_id = uuid4()
    user_id = uuid4()
    service = SimpleNamespace(
        send=AsyncMock(
            return_value=ChatResponse(
                conversation_id=conversation_id,
                answer="Xin chào!",
                products=[],
            )
        )
    )
    app, secret = _make_app(service)
    token = _access_token(secret, user_id=user_id)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/chat/messages",
            json={"message": "Xin chào", "conversation_id": str(conversation_id)},
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 200
    assert response.json() == {
        "conversation_id": str(conversation_id),
        "trace_id": None,
        "mode": "customer",
        "answer": "Xin chào!",
        "products": [],
        "applied_filters": {},
        "clarification": None,
        "comparison": [],
        "shops": [],
        "pending_action": None,
    }
    service.send.assert_awaited_once_with(
        user_id,
        "Xin chào",
        conversation_id,
        mode="customer",
        access_token=token,
        page_context=None,
    )


def test_chat_endpoint_maps_unfinished_response_to_service_unavailable(caplog):
    service = SimpleNamespace(send=AsyncMock(side_effect=AssistantUnavailable("private upstream")))
    app, secret = _make_app(service)
    token = _access_token(secret)

    with caplog.at_level("WARNING"), TestClient(app, raise_server_exceptions=False) as client:
        response = client.post(
            "/api/v1/chat/messages",
            json={"message": "Xin chào"},
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 503
    assert response.json() == {"detail": "Assistant is temporarily unavailable"}
    assert any(
        "Chat message failed (503): AssistantUnavailable" in record.message
        and record.exc_info is None
        for record in caplog.records
    )


def test_chat_endpoint_logs_traceback_for_internal_502_type_error(caplog):
    service = SimpleNamespace(send=AsyncMock(side_effect=TypeError("bad serialization")))
    app, secret = _make_app(service)
    token = _access_token(secret)

    with caplog.at_level("WARNING"), TestClient(app, raise_server_exceptions=False) as client:
        response = client.post(
            "/api/v1/chat/messages",
            json={"message": "Xin chào"},
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 502
    assert any(
        "Chat message failed (502): TypeError" in record.message
        and record.exc_info is not None
        for record in caplog.records
    )


def test_chat_endpoint_enforces_per_user_rate_limit():
    service = SimpleNamespace(
        send=AsyncMock(return_value=ChatResponse(conversation_id=uuid4(), answer="OK"))
    )
    app, secret = _make_app(service, RATE_LIMIT_REQUESTS=1, RATE_LIMIT_WINDOW_SECONDS=60)
    token = _access_token(secret, user_id=uuid4())

    with TestClient(app) as client:
        headers = {"Authorization": f"Bearer {token}"}
        assert client.post("/api/v1/chat/messages", json={"message": "1"}, headers=headers).status_code == 200
        assert client.post("/api/v1/chat/messages", json={"message": "2"}, headers=headers).status_code == 429
