"""Authenticated seller operations read-only backend client with PII sanitization."""

from __future__ import annotations

from typing import Any

from app.domain.seller import (
    LowStockVariantItem,
    SanitizedSellerOrderPage,
    SanitizedShopConversation,
    SellerAnalyticsArgs,
    SellerAnalyticsSummary,
    SellerApplicationSummary,
    SellerConversationMessagesArgs,
    SellerConversationsArgs,
    SellerLowStockArgs,
    SellerOrdersArgs,
    SellerProductDetailSummary,
    SellerProductsArgs,
    SellerProductSummary,
    SellerShopSummary,
)
from app.infrastructure.backend.catalog import raise_catalog_status_error
from app.infrastructure.backend.errors import CatalogRequestError, CatalogUnavailable
from app.infrastructure.backend.sanitizer import (
    sanitize_conversation_messages,
    sanitize_seller_conversations,
    sanitize_seller_order_page,
    sanitize_seller_product_detail,
)
from app.infrastructure.http_client import BackendHttpClient


class SellerOperationsClient:
    """Read-only client for seller shop analytics, inventory, orders, and inbox endpoints."""

    def __init__(self, http: BackendHttpClient) -> None:
        self._http = http

    def _auth_headers(self, access_token: str | None, feature: str) -> dict[str, str]:
        return self._http.bearer_headers(
            access_token,
            error_cls=CatalogRequestError,
            missing_message=f"{feature} requires an authenticated user token",
        )

    async def _get(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str],
    ) -> Any:
        return await self._http.request(
            "GET",
            path,
            params=params,
            headers=headers,
            unavailable_error=CatalogUnavailable,
            on_status_error=raise_catalog_status_error,
        )

    async def get_my_shops(self, *, access_token: str | None = None) -> list[SellerShopSummary]:
        headers = self._auth_headers(access_token, "Seller shops lookup")
        payload = await self._get("/seller/shops", headers=headers)
        if not isinstance(payload, list):
            raise CatalogUnavailable("Invalid seller shops response")
        return [SellerShopSummary.model_validate(item) for item in payload]

    async def get_my_seller_applications(
        self,
        *,
        access_token: str | None = None,
    ) -> list[SellerApplicationSummary]:
        headers = self._auth_headers(access_token, "Seller applications lookup")
        payload = await self._get("/seller-applications/me", headers=headers)
        if not isinstance(payload, list):
            raise CatalogUnavailable("Invalid seller applications response")
        return [SellerApplicationSummary.model_validate(item) for item in payload]

    async def get_seller_analytics(
        self,
        args: SellerAnalyticsArgs,
        *,
        access_token: str | None = None,
    ) -> SellerAnalyticsSummary:
        headers = self._auth_headers(access_token, "Seller analytics lookup")
        payload = await self._get(
            f"/seller/shops/{args.shop_id}/analytics",
            params={"days": args.days, "low_stock_threshold": args.low_stock_threshold},
            headers=headers,
        )
        return SellerAnalyticsSummary.model_validate(payload)

    async def get_seller_products(
        self,
        args: SellerProductsArgs,
        *,
        access_token: str | None = None,
    ) -> list[SellerProductSummary]:
        headers = self._auth_headers(access_token, "Seller products lookup")
        params: dict[str, Any] = {}
        if args.status is not None:
            params["status"] = args.status
        if args.search:
            params["search"] = args.search
        payload = await self._get(
            f"/seller/shops/{args.shop_id}/products",
            params=params or None,
            headers=headers,
        )
        if not isinstance(payload, list):
            raise CatalogUnavailable("Invalid seller products response")
        return [SellerProductSummary.model_validate(item) for item in payload]

    async def get_seller_product_detail(
        self,
        product_id: str,
        *,
        access_token: str | None = None,
    ) -> SellerProductDetailSummary:
        headers = self._auth_headers(access_token, "Seller product detail lookup")
        payload = await self._get(f"/seller/products/{product_id}", headers=headers)
        detail = SellerProductDetailSummary.model_validate(payload)
        return sanitize_seller_product_detail(detail)

    async def get_seller_low_stock(
        self,
        args: SellerLowStockArgs,
        *,
        access_token: str | None = None,
    ) -> list[LowStockVariantItem]:
        headers = self._auth_headers(access_token, "Seller low-stock lookup")
        payload = await self._get(
            f"/seller/inventory/shops/{args.shop_id}/low-stock",
            params={"threshold": args.threshold, "limit": args.limit},
            headers=headers,
        )
        if not isinstance(payload, list):
            raise CatalogUnavailable("Invalid low-stock response")
        return [LowStockVariantItem.model_validate(item) for item in payload]

    async def get_seller_orders(
        self,
        args: SellerOrdersArgs,
        *,
        access_token: str | None = None,
    ) -> SanitizedSellerOrderPage:
        headers = self._auth_headers(access_token, "Seller orders lookup")
        params: dict[str, Any] = {"page": args.page, "page_size": args.page_size}
        if args.status is not None:
            params["status"] = args.status
        payload = await self._get(
            f"/seller/shops/{args.shop_id}/orders",
            params=params,
            headers=headers,
        )
        if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
            raise CatalogUnavailable("Invalid seller orders response")
        return sanitize_seller_order_page(payload)

    async def get_seller_conversations(
        self,
        args: SellerConversationsArgs,
        *,
        access_token: str | None = None,
    ) -> list[SanitizedShopConversation]:
        headers = self._auth_headers(access_token, "Seller inbox lookup")
        payload = await self._get(
            f"/seller/shops/{args.shop_id}/messages/conversations",
            params={"limit": args.limit, "offset": args.offset},
            headers=headers,
        )
        if not isinstance(payload, list):
            raise CatalogUnavailable("Invalid seller conversations response")
        return sanitize_seller_conversations(payload)

    async def get_conversation_messages(
        self,
        args: SellerConversationMessagesArgs,
        *,
        access_token: str | None = None,
        customer_id: str | None = None,
    ) -> list[dict[str, Any]]:
        headers = self._auth_headers(access_token, "Conversation messages lookup")
        payload = await self._get(
            f"/messages/conversations/{args.conversation_id}/messages",
            params={"limit": args.limit},
            headers=headers,
        )
        if not isinstance(payload, list):
            raise CatalogUnavailable("Invalid conversation messages response")
        return sanitize_conversation_messages(payload, customer_id=customer_id)
