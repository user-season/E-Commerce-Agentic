"""Shared async HTTP transport for communicating with ecom-backend."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

import httpx

RETRYABLE_STATUS_CODES = frozenset({502, 503, 504})

StatusErrorHandler = Callable[[int, str, httpx.HTTPStatusError], None]


class BackendHttpClient:
    """Reusable HTTP client with idempotent GET retries, auth headers, and typed error hooks."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        base_url: str,
        *,
        max_retries: int = 1,
        api_key: str | None = None,
    ) -> None:
        self.client = client
        self.base_url = base_url.rstrip("/")
        self.max_retries = max(0, max_retries)
        self.api_key = api_key

    def bearer_headers(
        self,
        access_token: str | None,
        *,
        error_cls: type[Exception],
        missing_message: str,
        include_agent_key: bool = False,
    ) -> dict[str, str]:
        if not access_token:
            raise error_cls(missing_message)
        headers = {"Authorization": f"Bearer {access_token}"}
        if include_agent_key and self.api_key is not None:
            headers["X-Agent-API-Key"] = self.api_key
        return headers

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        allow_404: bool = False,
        expect_json: bool = True,
        unavailable_error: type[Exception] = RuntimeError,
        on_http_status: Callable[[httpx.Response], Any] | None = None,
        on_status_error: StatusErrorHandler | None = None,
        unreachable_message: str | None = None,
        invalid_response_message: str | None = None,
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
                if on_http_status is not None:
                    on_http_status(response)
                response.raise_for_status()
                if not expect_json or response.status_code == 204:
                    return True
                return response.json()
            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code
                if on_status_error is not None:
                    on_status_error(status_code, path, exc)
                last_exc = exc
                if status_code not in RETRYABLE_STATUS_CODES or attempt + 1 >= attempts:
                    raise unavailable_error(
                        f"Backend rejected request (HTTP {status_code})"
                    ) from exc
            except (httpx.TimeoutException, httpx.ConnectError, httpx.ReadError) as exc:
                last_exc = exc
                if attempt + 1 >= attempts:
                    if unreachable_message:
                        raise unavailable_error(unreachable_message) from exc
                    raise unavailable_error from exc
            except (httpx.HTTPError, ValueError, TypeError) as exc:
                if invalid_response_message:
                    raise unavailable_error(invalid_response_message) from exc
                raise unavailable_error from exc
            await asyncio.sleep(0.05 * (attempt + 1))
        raise unavailable_error from last_exc
