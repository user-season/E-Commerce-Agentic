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

    async def list_pending_seller_applications(self, access_token: str) -> list[dict[str, Any]]:
        data = await self._get("/admin/seller-applications", access_token=access_token)
        return data if isinstance(data, list) else []

    async def get_product_detail(self, access_token: str, product_id: str) -> dict[str, Any]:
        return await self._get(f"/admin/products/{product_id}", access_token=access_token)

    async def list_shops(
        self,
        access_token: str,
        *,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
        search: str | None = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"page": page, "page_size": page_size}
        if status and status != "all":
            params["status"] = status
        if search and search.strip():
            params["search"] = search.strip()
        data = await self._get("/admin/shops", access_token=access_token, params=params)
        return data if isinstance(data, list) else []

    async def get_shop_detail(self, access_token: str, shop_id: str) -> dict[str, Any]:
        return await self._get(f"/admin/shops/{shop_id}", access_token=access_token)

    async def list_orders(
        self,
        access_token: str,
        *,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
        search: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"page": page, "page_size": page_size}
        if status and status != "all":
            params["status"] = status
        if search and search.strip():
            params["search"] = search.strip()
        return await self._get("/admin/orders", access_token=access_token, params=params)

    async def list_ai_turns(
        self,
        access_token: str,
        *,
        page: int = 1,
        page_size: int = 20,
        mode: str = "all",
        status: str = "all",
        error_type: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "page": page,
            "page_size": page_size,
            "mode": mode,
            "status": status,
        }
        if error_type and error_type.strip():
            params["error_type"] = error_type.strip()
        return await self._get("/admin/ai/turns", access_token=access_token, params=params)

    async def list_audit_logs(
        self,
        access_token: str,
        *,
        page: int = 1,
        page_size: int = 20,
        action: str | None = None,
        entity_type: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"page": page, "page_size": page_size}
        if action and action.strip():
            params["action"] = action.strip()
        if entity_type and entity_type.strip():
            params["entity_type"] = entity_type.strip()
        return await self._get("/admin/audit-logs", access_token=access_token, params=params)

    async def get_active_recommendation_model(self, access_token: str) -> dict[str, Any] | None:
        try:
            return await self._get(
                "/admin/recommendation/deployments/active", access_token=access_token
            )
        except CatalogNotFound:
            return None

    async def list_recommendation_models(self, access_token: str) -> list[dict[str, Any]]:
        data = await self._get("/admin/recommendation/models", access_token=access_token)
        return data if isinstance(data, list) else []

    async def list_recommendation_training_jobs(
        self, access_token: str, *, limit: int = 5
    ) -> list[dict[str, Any]]:
        data = await self._get(
            "/admin/recommendation/training-jobs",
            access_token=access_token,
            params={"limit": limit},
        )
        return data if isinstance(data, list) else []

    async def list_recommendation_extraction_jobs(
        self, access_token: str, *, limit: int = 5
    ) -> list[dict[str, Any]]:
        data = await self._get(
            "/admin/recommendation/dataset-extractions",
            access_token=access_token,
            params={"limit": limit},
        )
        return data if isinstance(data, list) else []
