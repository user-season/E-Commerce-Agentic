import asyncio
import logging
from typing import Any
from uuid import UUID

import httpx
from pydantic import ValidationError

from app.domain.chat import (
    ChatMode,
    ConversationDetail,
    ConversationState,
    ConversationSummary,
    StoredMessage,
)

logger = logging.getLogger(__name__)
_RETRYABLE_STATUS_CODES = frozenset({502, 503, 504})


class ConversationStoreUnavailable(RuntimeError):
    """Raised when the remote conversation storage backend cannot be reached or rejects the service."""


class BackendConversationStore:
    """Async conversation store backed by ecom-backend's PostgreSQL REST API."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        base_url: str,
        *,
        api_key: str,
        max_retries: int = 1,
    ):
        self.client = client
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.max_retries = max(0, max_retries)

    def _headers(self, access_token: str | None, *, include_agent_key: bool = False) -> dict[str, str]:
        if not access_token:
            raise ConversationStoreUnavailable("Conversation storage requires an authenticated user token")
        headers = {"Authorization": f"Bearer {access_token}"}
        if include_agent_key:
            headers["X-Agent-API-Key"] = self.api_key
        return headers

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        headers: dict[str, str],
        allow_404: bool = False,
        expect_json: bool = True,
    ) -> Any:
        attempts = (self.max_retries + 1) if method.upper() == "GET" else 1
        last_exc: Exception | None = None
        for attempt in range(attempts):
            try:
                response = await self.client.request(
                    method,
                    f"{self.base_url}{path}",
                    params=params,
                    json=json_body,
                    headers=headers,
                )
                if response.status_code == 404 and allow_404:
                    return None
                if response.status_code == 409:
                    raise RuntimeError("Conversation ID collision")
                response.raise_for_status()
                if not expect_json or response.status_code == 204:
                    return True
                return response.json()
            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code
                last_exc = exc
                if status_code not in _RETRYABLE_STATUS_CODES or attempt + 1 >= attempts:
                    raise ConversationStoreUnavailable(
                        f"Conversation store rejected request (HTTP {status_code})"
                    ) from exc
            except (httpx.TimeoutException, httpx.ConnectError, httpx.ReadError) as exc:
                last_exc = exc
                if attempt + 1 >= attempts:
                    raise ConversationStoreUnavailable("Conversation store is unreachable") from exc
            except (httpx.HTTPError, ValueError, TypeError) as exc:
                raise ConversationStoreUnavailable("Conversation store returned an invalid response") from exc
            await asyncio.sleep(0.05 * (attempt + 1))
        raise ConversationStoreUnavailable("Conversation store unavailable") from last_exc

    async def load_context(
        self,
        conversation_id: UUID,
        owner_id: UUID,
        limit: int,
        *,
        mode: ChatMode = "customer",
        access_token: str | None = None,
    ) -> tuple[list[StoredMessage], ConversationState] | None:
        del owner_id  # Owner is enforced by backend via the authenticated user's JWT.
        payload = await self._request(
            "GET",
            f"/assistant/conversations/{conversation_id}/context",
            params={"mode": mode, "limit": limit},
            headers=self._headers(access_token, include_agent_key=True),
            allow_404=True,
        )
        if payload is None:
            return None
        messages = [StoredMessage.model_validate(item) for item in payload.get("messages", [])]
        raw_state = payload.get("state")
        try:
            state = ConversationState.model_validate(raw_state if isinstance(raw_state, dict) else {})
        except (ValidationError, ValueError, TypeError):
            state = ConversationState()
        return messages, state

    async def save_turn(
        self,
        conversation_id: UUID,
        owner_id: UUID,
        user_message: str,
        answer: str,
        state: ConversationState | None = None,
        *,
        mode: ChatMode = "customer",
        access_token: str | None = None,
        expect_existing: bool = False,
        telemetry: dict[str, Any] | None = None,
    ) -> None:
        del owner_id  # Owner is enforced by backend via the authenticated user's JWT.
        body: dict[str, Any] = {
            "mode": mode,
            "user_message": user_message,
            "assistant_message": answer,
            "state": (state or ConversationState()).model_dump(mode="json"),
            "expect_existing": expect_existing,
        }
        if telemetry is not None:
            body["telemetry"] = telemetry
        result = await self._request(
            "POST",
            f"/assistant/conversations/{conversation_id}/turns",
            json_body=body,
            headers=self._headers(access_token, include_agent_key=True),
            allow_404=True,
        )
        if result is None:
            raise PermissionError("Conversation not found")

    async def record_telemetry(
        self,
        telemetry: dict[str, Any],
        *,
        access_token: str | None = None,
    ) -> None:
        """Best-effort telemetry reporting for failed/timed-out turns; never raises."""
        if not access_token:
            return
        try:
            response = await self.client.request(
                "POST",
                f"{self.base_url}/assistant/telemetry/turns",
                json=telemetry,
                headers=self._headers(access_token, include_agent_key=True),
                timeout=3.0,
            )
            response.raise_for_status()
        except (httpx.HTTPError, ValueError, RuntimeError) as exc:
            logger.warning("Best-effort AI telemetry export failed: %s", type(exc).__name__)

    async def list_conversations(
        self,
        owner_id: UUID,
        limit: int = 20,
        mode: ChatMode = "customer",
        *,
        access_token: str | None = None,
    ) -> list[ConversationSummary]:
        del owner_id
        payload = await self._request(
            "GET",
            "/assistant/conversations",
            params={"mode": mode, "limit": max(1, min(limit, 50))},
            headers=self._headers(access_token),
        )
        return [ConversationSummary.model_validate(item) for item in payload]

    async def get_conversation(
        self,
        conversation_id: UUID,
        owner_id: UUID,
        message_limit: int = 100,
        mode: ChatMode = "customer",
        *,
        access_token: str | None = None,
    ) -> ConversationDetail | None:
        del owner_id
        payload = await self._request(
            "GET",
            f"/assistant/conversations/{conversation_id}",
            params={"mode": mode, "limit": max(1, min(message_limit, 200))},
            headers=self._headers(access_token),
            allow_404=True,
        )
        if payload is None:
            return None
        return ConversationDetail.model_validate(payload)

    async def delete_conversation(
        self,
        conversation_id: UUID,
        owner_id: UUID,
        mode: ChatMode = "customer",
        *,
        access_token: str | None = None,
    ) -> bool:
        del owner_id
        result = await self._request(
            "DELETE",
            f"/assistant/conversations/{conversation_id}",
            params={"mode": mode},
            headers=self._headers(access_token),
            allow_404=True,
            expect_json=False,
        )
        return bool(result)
