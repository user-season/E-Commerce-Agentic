"""HTTP client for Admin Copilot read-only operational endpoints."""

from __future__ import annotations

from typing import Any

import httpx

from app.infrastructure.backend.errors import CatalogNotFound, CatalogRequestError, CatalogUnavailable


class BackendAdminClient:
    """Fetches admin dashboard, system health, AI analytics, and pending moderation queues."""

    def __init__(self, http_client: httpx.AsyncClient, base_url: str) -> None:
        self._http = http_client
        self._base = base_url.rstrip("/")

    async def _get(
        self,
        path: str,
        *,
        access_token: str,
        params: dict[str, Any] | None = None,
    ) -> Any:
        try:
            response = await self._http.get(
                f"{self._base}{path}",
                headers={"Authorization": f"Bearer {access_token}"},
                params=params,
            )
        except httpx.HTTPError as exc:
            raise CatalogUnavailable("Backend admin API unreachable") from exc

        if response.status_code == 404:
            raise CatalogNotFound("Admin resource not found")
        if response.status_code in (401, 403):
            raise CatalogRequestError("Tài khoản không có quyền Quản trị viên (ADMIN).")
        if response.status_code >= 500:
            raise CatalogUnavailable("Backend admin API returned server error")
        return response.json()

    async def get_dashboard(self, access_token: str) -> dict[str, Any]:
        return await self._get("/admin/dashboard", access_token=access_token)

    async def get_system_health(self, access_token: str) -> dict[str, Any]:
        return await self._get("/admin/system/health", access_token=access_token)

    async def get_ai_overview(
        self,
        access_token: str,
        *,
        days: int = 7,
        mode: str = "all",
    ) -> dict[str, Any]:
        return await self._get(
            "/admin/ai/overview",
            access_token=access_token,
            params={"days": days, "mode": mode},
        )

    async def list_pending_products(self, access_token: str) -> list[dict[str, Any]]:
        data = await self._get("/admin/products/pending", access_token=access_token)
        return data if isinstance(data, list) else []
