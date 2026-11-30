"""Facade composing domain-specific backend clients (catalog, customer, seller)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

import httpx

from app.domain.catalog import (
    CatalogMetadata,
    CatalogPage,
    ProductDetail,
    RecommendationResult,
    RecommendationsArgs,
    ReviewPage,
    SearchProductsArgs,
    ShopCard,
    ShopPage,
    ShopSearchArgs,
)
from app.domain.customer import (
    CartSummary,
    CheckoutQuoteArgs,
    CheckoutQuoteSummary,
    CustomerAddress,
    MyOrdersArgs,
    OrderPage,
)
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
from app.infrastructure.backend.admin import BackendAdminClient
from app.infrastructure.backend.catalog import PublicCatalogClient
from app.infrastructure.backend.customer import CustomerAccountClient
from app.infrastructure.backend.errors import (
    CatalogNotFound,
    CatalogRequestError,
    CatalogUnavailable,
)
from app.infrastructure.backend.seller import SellerOperationsClient
from app.infrastructure.http_client import BackendHttpClient

__all__ = [
    "CatalogClient",
    "CatalogNotFound",
    "CatalogRequestError",
    "CatalogUnavailable",
]


class CatalogClient:
    """Backward-compatible facade over PublicCatalogClient, CustomerAccountClient, and SellerOperationsClient."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        base_url: str,
        *,
        max_retries: int = 1,
        metadata_cache_ttl: float = 300.0,
    ) -> None:
        self.client = client
        self.base_url = base_url.rstrip("/")
        self.max_retries = max(0, max_retries)
        self.metadata_cache_ttl = max(0.0, metadata_cache_ttl)
        self.http = BackendHttpClient(client, self.base_url, max_retries=self.max_retries)
        self.public = PublicCatalogClient(self.http, metadata_cache_ttl=self.metadata_cache_ttl)
        self.customer = CustomerAccountClient(self.http)
        self.seller = SellerOperationsClient(self.http)
        self.admin = BackendAdminClient(client, self.base_url)

    async def _get(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        return await self.public._get(path, params=params, headers=headers)

    async def _post(
        self,
        path: str,
        json_body: dict[str, Any],
        headers: dict[str, str] | None = None,
    ) -> Any:
        return await self.public._post(path, json_body=json_body, headers=headers)

    # ─── Public catalog & recommendations ────────────────────────────────────

    async def search(self, args: SearchProductsArgs) -> CatalogPage:
        return await self.public.search(args)

    async def get_product_detail(self, product_id: str) -> ProductDetail:
        return await self.public.get_product_detail(product_id)

    async def get_shop_detail(self, shop_id: str) -> ShopCard:
        return await self.public.get_shop_detail(shop_id)

    async def get_product_reviews(
        self,
        product_id: str,
        *,
        page: int = 1,
        page_size: int = 5,
    ) -> ReviewPage:
        return await self.public.get_product_reviews(product_id, page=page, page_size=page_size)

    async def search_shops(self, args: ShopSearchArgs | dict[str, Any]) -> ShopPage:
        return await self.public.search_shops(args)

    async def get_catalog_metadata(self, kind: str = "all") -> CatalogMetadata:
        return await self.public.get_catalog_metadata(kind)

    async def get_recommendations(
        self,
        args: RecommendationsArgs,
        *,
        access_token: str | None = None,
    ) -> RecommendationResult:
        return await self.public.get_recommendations(args, access_token=access_token)

    # ─── Customer account ────────────────────────────────────────────────────

    async def get_cart(self, *, access_token: str | None = None) -> CartSummary:
        return await self.customer.get_cart(access_token=access_token)

    async def get_orders(
        self,
        args: MyOrdersArgs,
        *,
        access_token: str | None = None,
    ) -> OrderPage:
        return await self.customer.get_orders(args, access_token=access_token)

    async def get_order_detail(
        self,
        order_id: str,
        *,
        access_token: str | None = None,
    ) -> dict[str, Any]:
        return await self.customer.get_order_detail(order_id, access_token=access_token)

    async def get_addresses(self, *, access_token: str | None = None) -> list[CustomerAddress]:
        return await self.customer.get_addresses(access_token=access_token)

    async def get_checkout_quote(
        self,
        args: CheckoutQuoteArgs,
        *,
        access_token: str | None = None,
    ) -> CheckoutQuoteSummary:
        return await self.customer.get_checkout_quote(args, access_token=access_token)

    async def get_wishlist(self, *, access_token: str | None = None) -> list[UUID]:
        return await self.customer.get_wishlist(access_token=access_token)

    async def get_followed_shops(self, *, access_token: str | None = None) -> list[UUID]:
        return await self.customer.get_followed_shops(access_token=access_token)

    # ─── Seller operations ───────────────────────────────────────────────────

    async def get_my_shops(self, *, access_token: str | None = None) -> list[SellerShopSummary]:
        return await self.seller.get_my_shops(access_token=access_token)

    async def get_my_seller_applications(
        self,
        *,
        access_token: str | None = None,
    ) -> list[SellerApplicationSummary]:
        return await self.seller.get_my_seller_applications(access_token=access_token)

    async def get_seller_analytics(
        self,
        args: SellerAnalyticsArgs,
        *,
        access_token: str | None = None,
    ) -> SellerAnalyticsSummary:
        return await self.seller.get_seller_analytics(args, access_token=access_token)

    async def get_seller_products(
        self,
        args: SellerProductsArgs,
        *,
        access_token: str | None = None,
    ) -> list[SellerProductSummary]:
        return await self.seller.get_seller_products(args, access_token=access_token)

    async def get_seller_product_detail(
        self,
        product_id: str,
        *,
        access_token: str | None = None,
    ) -> SellerProductDetailSummary:
        return await self.seller.get_seller_product_detail(product_id, access_token=access_token)

    async def get_seller_low_stock(
        self,
        args: SellerLowStockArgs,
        *,
        access_token: str | None = None,
    ) -> list[LowStockVariantItem]:
        return await self.seller.get_seller_low_stock(args, access_token=access_token)

    async def get_seller_orders(
        self,
        args: SellerOrdersArgs,
        *,
        access_token: str | None = None,
    ) -> SanitizedSellerOrderPage:
        return await self.seller.get_seller_orders(args, access_token=access_token)

    async def get_seller_conversations(
        self,
        args: SellerConversationsArgs,
        *,
        access_token: str | None = None,
    ) -> list[SanitizedShopConversation]:
        return await self.seller.get_seller_conversations(args, access_token=access_token)

    async def get_conversation_messages(
        self,
        args: SellerConversationMessagesArgs,
        *,
        access_token: str | None = None,
        customer_id: str | None = None,
    ) -> list[dict[str, Any]]:
        return await self.seller.get_conversation_messages(
            args,
            access_token=access_token,
            customer_id=customer_id,
        )
