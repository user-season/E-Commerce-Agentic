"""Backend gateway for AI assistant endpoints with authoritative DB role authorization."""

from __future__ import annotations

import json
import logging
from typing import Any
from uuid import UUID

import httpx
from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse

from app.api.deps import DB, CurrentUser
from app.core.config import get_settings
from app.modules.auth.auth_service import get_user_roles

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/assistant/chat", tags=["Assistant Gateway"])

_SELLER_ACTION_TYPES = frozenset({
    "advance_shop_order",
    "reply_review",
    "send_conversation_reply",
    "adjust_variant_stock",
})

_SHARED_GATEWAY_CLIENT: httpx.AsyncClient | None = None
_SHARED_GATEWAY_TIMEOUT: float | None = None


def get_shared_gateway_client(timeout: float) -> httpx.AsyncClient:
    """Return a shared pooled AsyncClient for proxying requests to ecom-agent."""
    global _SHARED_GATEWAY_CLIENT, _SHARED_GATEWAY_TIMEOUT
    if (
        _SHARED_GATEWAY_CLIENT is None
        or _SHARED_GATEWAY_CLIENT.is_closed
        or _SHARED_GATEWAY_TIMEOUT != timeout
    ):
        limits = httpx.Limits(
            max_connections=50,
            max_keepalive_connections=20,
            keepalive_expiry=30.0,
        )
        _SHARED_GATEWAY_CLIENT = httpx.AsyncClient(timeout=timeout, limits=limits)
        _SHARED_GATEWAY_TIMEOUT = timeout
    return _SHARED_GATEWAY_CLIENT


async def close_shared_gateway_client() -> None:
    """Close the shared AsyncClient cleanly during FastAPI lifespan shutdown."""
    global _SHARED_GATEWAY_CLIENT, _SHARED_GATEWAY_TIMEOUT
    client = _SHARED_GATEWAY_CLIENT
    _SHARED_GATEWAY_CLIENT = None
    _SHARED_GATEWAY_TIMEOUT = None
    if client is not None and not client.is_closed:
        await client.aclose()


def _agent_base_url() -> str:
    return get_settings().AGENT_BASE_URL.rstrip("/")


def ensure_mode_allowed(db: DB, user_id: UUID, mode: str) -> None:
    if mode not in ("customer", "seller", "admin"):
        raise HTTPException(status_code=422, detail="Unsupported assistant mode")
    roles = {role.upper() for role in get_user_roles(db, user_id)}
    if mode == "admin" and "ADMIN" not in roles:
        raise HTTPException(status_code=403, detail="Admin role required for admin assistant mode")
    if mode == "seller" and "SELLER" not in roles:
        raise HTTPException(status_code=403, detail="Seller role required for seller assistant mode")


_ensure_mode_allowed = ensure_mode_allowed


def _ensure_action_allowed(db: DB, user_id: UUID, action_type: str) -> None:
    if action_type in _SELLER_ACTION_TYPES:
        roles = {role.upper() for role in get_user_roles(db, user_id)}
        if "SELLER" not in roles:
            raise HTTPException(status_code=403, detail="Seller role required for this action")


def _forward_headers(request: Request) -> dict[str, str]:
    agent_key = get_settings().AGENT_API_KEY.get_secret_value().strip()
    if not agent_key:
        raise HTTPException(status_code=503, detail="Assistant service is not configured")
    headers: dict[str, str] = {"X-Agent-API-Key": agent_key}
    auth = request.headers.get("authorization")
    if auth:
        headers["Authorization"] = auth
    forwarded = request.headers.get("x-forwarded-for")
    client_ip = forwarded or (request.client.host if request.client else "")
    if client_ip:
        headers["X-Forwarded-For"] = client_ip
    return headers


async def _proxy_json(
    method: str,
    path: str,
    request: Request,
    *,
    json_body: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
) -> Response:
    timeout = get_settings().AGENT_TIMEOUT_SECONDS
    url = f"{_agent_base_url()}/api/v1{path}"
    try:
        client = get_shared_gateway_client(timeout)
        upstream = await client.request(
            method,
            url,
            headers=_forward_headers(request),
            json=json_body,
            params=params,
        )
    except httpx.HTTPError as exc:
        logger.warning("Agent gateway request failed (%s %s): %s", method, path, exc)
        raise HTTPException(status_code=503, detail="Assistant service is temporarily unavailable") from None

    if upstream.status_code == 204:
        return Response(status_code=204)
    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        media_type=upstream.headers.get("content-type", "application/json"),
    )


async def _proxy_sse(
    path: str,
    request: Request,
    *,
    json_body: dict[str, Any],
) -> StreamingResponse:
    timeout = get_settings().AGENT_TIMEOUT_SECONDS
    url = f"{_agent_base_url()}/api/v1{path}"
    headers = {**_forward_headers(request), "Accept": "text/event-stream"}

    async def _stream():
        try:
            client = get_shared_gateway_client(timeout)
            async with client.stream("POST", url, headers=headers, json=json_body) as upstream:
                if upstream.status_code >= 400:
                    detail = (await upstream.aread()).decode("utf-8", errors="ignore")
                    err_json = json.dumps(
                        {"status": upstream.status_code, "detail": detail or "Assistant request failed"},
                        ensure_ascii=False,
                    )
                    yield f"event: error\ndata: {err_json}\n\n".encode("utf-8")
                    return
                async for chunk in upstream.aiter_bytes():
                    if chunk:
                        yield chunk
        except httpx.HTTPError as exc:
            logger.warning("Agent SSE gateway failed (%s): %s", path, exc)
            yield b'event: error\ndata: {"status": 503, "detail": "Assistant service is temporarily unavailable"}\n\n'

    return StreamingResponse(
        _stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


@router.post("/messages")
async def gateway_send_message(request: Request, db: DB, user: CurrentUser):
    body = await request.json()
    _ensure_mode_allowed(db, user.id, str(body.get("mode") or "customer"))
    return await _proxy_json("POST", "/chat/messages", request, json_body=body)


@router.post("/messages/stream")
async def gateway_send_message_stream(request: Request, db: DB, user: CurrentUser):
    body = await request.json()
    _ensure_mode_allowed(db, user.id, str(body.get("mode") or "customer"))
    return await _proxy_sse("/chat/messages/stream", request, json_body=body)


@router.get("/conversations")
async def gateway_list_conversations(
    request: Request,
    db: DB,
    user: CurrentUser,
    limit: int = Query(default=20, ge=1, le=50),
    mode: str = Query(default="customer"),
):
    _ensure_mode_allowed(db, user.id, mode)
    return await _proxy_json("GET", "/chat/conversations", request, params={"limit": limit, "mode": mode})


@router.get("/conversations/{conversation_id}")
async def gateway_get_conversation(
    conversation_id: UUID,
    request: Request,
    db: DB,
    user: CurrentUser,
    limit: int = Query(default=100, ge=1, le=200),
    mode: str = Query(default="customer"),
):
    _ensure_mode_allowed(db, user.id, mode)
    return await _proxy_json(
        "GET",
        f"/chat/conversations/{conversation_id}",
        request,
        params={"limit": limit, "mode": mode},
    )


@router.delete("/conversations/{conversation_id}", status_code=204)
async def gateway_delete_conversation(
    conversation_id: UUID,
    request: Request,
    db: DB,
    user: CurrentUser,
    mode: str = Query(default="customer"),
):
    _ensure_mode_allowed(db, user.id, mode)
    return await _proxy_json(
        "DELETE",
        f"/chat/conversations/{conversation_id}",
        request,
        params={"mode": mode},
    )


@router.post("/actions/execute")
async def gateway_execute_action(request: Request, db: DB, user: CurrentUser):
    body = await request.json()
    _ensure_action_allowed(db, user.id, str(body.get("action_type") or ""))
    return await _proxy_json("POST", "/chat/actions/execute", request, json_body=body)
