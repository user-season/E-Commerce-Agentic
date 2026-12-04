"""HTTP client for executing user-confirmed HITL actions against ecom-backend."""

from __future__ import annotations

from typing import Any
from uuid import UUID

import httpx

from app.infrastructure.backend.errors import CatalogNotFound, CatalogRequestError, CatalogUnavailable


class BackendActionsClient:
    """Thin authenticated mutation client forwarding user-confirmed HITL actions."""

    def __init__(self, http_client: httpx.AsyncClient, base_url: str) -> None:
        self._http = http_client
        self._base = base_url.rstrip("/")

    async def _request(
        self,
        method: str,
        path: str,
        *,
        access_token: str,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {access_token}"}
        try:
            response = await self._http.request(
                method,
                f"{self._base}{path}",
                headers=headers,
                json=json_body,
            )
        except httpx.HTTPError as exc:
            raise CatalogUnavailable("Backend service unreachable") from exc

        if response.status_code == 404:
            raise CatalogNotFound("Requested resource not found")
        if response.status_code in (400, 401, 403, 409, 422):
            detail = "Thao tác bị từ chối bởi hệ thống."
            try:
                body = response.json()
                if isinstance(body, dict) and isinstance(body.get("detail"), str):
                    detail = body["detail"]
            except ValueError:
                pass
            raise CatalogRequestError(detail)
        if response.status_code >= 500:
            raise CatalogUnavailable("Backend error while executing action")
        if response.status_code == 204 or not response.content:
            return {}
        try:
            data = response.json()
            return data if isinstance(data, dict) else {"result": data}
        except ValueError:
            return {}

    async def add_to_cart(self, access_token: str, variant_id: UUID, quantity: int) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/cart/items",
            access_token=access_token,
            json_body={"variant_id": str(variant_id), "quantity": quantity},
        )

    async def set_wishlist(self, access_token: str, product_id: UUID, *, add: bool = True) -> dict[str, Any]:
        method = "POST" if add else "DELETE"
        return await self._request(method, f"/users/me/wishlists/{product_id}", access_token=access_token)

    async def set_follow_shop(self, access_token: str, shop_id: UUID, *, follow: bool = True) -> dict[str, Any]:
        method = "POST" if follow else "DELETE"
        return await self._request(method, f"/users/me/followed-shops/{shop_id}", access_token=access_token)

    async def cancel_shop_order(self, access_token: str, shop_order_id: UUID) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/orders/shop-orders/{shop_order_id}/cancel",
            access_token=access_token,
        )

    async def advance_shop_order(self, access_token: str, shop_order_id: UUID) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/seller/shop-orders/{shop_order_id}/advance",
            access_token=access_token,
        )

    async def reply_review(
        self,
        access_token: str,
        shop_id: UUID,
        review_id: UUID,
        reply: str,
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/seller/shops/{shop_id}/reviews/{review_id}/reply",
            access_token=access_token,
            json_body={"reply": reply},
        )

    async def send_conversation_reply(
        self,
        access_token: str,
        conversation_id: UUID,
        body: str,
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/messages/conversations/{conversation_id}/messages",
            access_token=access_token,
            json_body={"body": body},
        )

    async def adjust_variant_stock(
        self,
        access_token: str,
        variant_id: UUID,
        delta: int,
        reason: str,
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/seller/inventory/{variant_id}/adjust",
            access_token=access_token,
            json_body={"delta": delta, "reason": reason},
        )
