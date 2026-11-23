from datetime import UTC, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import jwt
from app.application.chat_service import AssistantUnavailable
from app.core.config import Settings, get_settings
from app.domain.chat import ChatResponse
from app.representation.api.v1.v1_routes import router
from fastapi import FastAPI
from fastapi.testclient import TestClient


def _make_app(service):
    settings = Settings(
        OPENAI_API_KEY="test-key",
        JWT_SECRET="test-secret-with-at-least-32-bytes-long",
    )
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[get_settings] = lambda: settings
    app.state.chat_service = service
    return app, settings.JWT_SECRET.get_secret_value()


def test_chat_endpoint_requires_valid_backend_access_token():
    app, secret = _make_app(SimpleNamespace())

    with TestClient(app) as client:
        assert client.post("/api/v1/chat/messages", json={"message": "hi"}).status_code == 401
        token = jwt.encode({
            "sub": str(uuid4()), "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            "type": "refresh",
        }, secret, algorithm="HS256")
        response = client.post(
            "/api/v1/chat/messages", json={"message": "hi"},
            headers={"Authorization": f"Bearer {token}"},
        )
    assert response.status_code == 401


def test_chat_endpoint_passes_authenticated_request_to_service():
    conversation_id = uuid4()
    user_id = uuid4()
    service = SimpleNamespace(send=AsyncMock(return_value=ChatResponse(
        conversation_id=conversation_id,
        answer="Xin chào!",
        products=[],
    )))
    app, secret = _make_app(service)
    token = jwt.encode({
        "sub": str(user_id), "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        "type": "access",
    }, secret, algorithm="HS256")

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/chat/messages",
            json={"message": "Xin chào", "conversation_id": str(conversation_id)},
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 200
    assert response.json() == {
        "conversation_id": str(conversation_id), "answer": "Xin chào!", "products": [],
        "applied_filters": {}, "clarification": None, "comparison": [], "shops": [],
    }
    service.send.assert_awaited_once_with(user_id, "Xin chào", conversation_id)


def test_chat_endpoint_maps_unfinished_response_to_service_unavailable():
    service = SimpleNamespace(send=AsyncMock(side_effect=AssistantUnavailable("private upstream")))
    app, secret = _make_app(service)
    token = jwt.encode({
        "sub": str(uuid4()), "exp": datetime.now(UTC) + timedelta(minutes=5),
        "type": "access",
    }, secret, algorithm="HS256")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.post(
            "/api/v1/chat/messages", json={"message": "Xin chào"},
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 503
    assert response.json() == {"detail": "Assistant is temporarily unavailable"}
