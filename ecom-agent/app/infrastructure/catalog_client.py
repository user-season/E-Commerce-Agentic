import asyncio
import json
import time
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
    SanitizedSellerOrder,
    SanitizedSellerOrderItem,
    SanitizedSellerOrderPage,
    SanitizedShopConversation,
    SanitizedShopMessage,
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


class CatalogUnavailable(RuntimeError):
    pass


class CatalogNotFound(RuntimeError):
    pass


class CatalogRequestError(RuntimeError):
    pass


_RETRYABLE_STATUS_CODES = frozenset({502, 503, 504})


class CatalogClient:
    def __init__(
        self,
        client: httpx.AsyncClient,
        base_url: str,
        *,
        max_retries: int = 1,
        metadata_cache_ttl: float = 300.0,
    ):
        self.client = client
        self.base_url = base_url.rstrip("/")
        self.max_retries = max(0, max_retries)
        self.metadata_cache_ttl = max(0.0, metadata_cache_ttl)
        self._metadata_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}

    def _auth_headers(self, access_token: str | None, feature: str) -> dict[str, str]:
        if not access_token:
            raise CatalogRequestError(f"{feature} requires an authenticated user token")
        return {"Authorization": f"Bearer {access_token}"}

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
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
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code
                if status_code == 404:
                    raise CatalogNotFound(f"Catalog resource not found: {path}") from exc
                if 400 <= status_code < 500:
                    raise CatalogRequestError(f"Catalog rejected request ({status_code})") from exc
                last_exc = exc
                if status_code not in _RETRYABLE_STATUS_CODES or attempt + 1 >= attempts:
                    raise CatalogUnavailable from exc
            except (httpx.TimeoutException, httpx.ConnectError, httpx.ReadError) as exc:
                last_exc = exc
                if attempt + 1 >= attempts:
                    raise CatalogUnavailable from exc
            except (httpx.HTTPError, ValueError, TypeError) as exc:
                raise CatalogUnavailable from exc
            await asyncio.sleep(0.05 * (attempt + 1))
        raise CatalogUnavailable from last_exc

    async def _get(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        return await self._request("GET", path, params=params, headers=headers)

    async def _post(
        self,
        path: str,
        json_body: dict[str, Any],
        headers: dict[str, str] | None = None,
    ) -> Any:
        return await self._request("POST", path, json_body=json_body, headers=headers)

    async def search(self, args: SearchProductsArgs) -> CatalogPage:
        params = args.backend_params()
        if "attributes" in params:
            params["attributes"] = json.dumps(params["attributes"], ensure_ascii=False)
        payload = await self._get("/products", params)
        return CatalogPage.model_validate(payload)

    async def get_product_detail(self, product_id: str) -> ProductDetail:
        return ProductDetail.model_validate(await self._get(f"/products/{product_id}"))

    async def get_shop_detail(self, shop_id: str) -> ShopCard:
        return ShopCard.model_validate(await self._get(f"/shops/{shop_id}"))

    async def get_product_reviews(
        self, product_id: str, *, page: int = 1, page_size: int = 5,
    ) -> ReviewPage:
        payload = await self._get(
            f"/reviews/product/{product_id}/summary", {"page": page, "page_size": page_size},
        )
        return ReviewPage.model_validate(payload)

    async def search_shops(self, args: ShopSearchArgs | dict[str, Any]) -> ShopPage:
        args = ShopSearchArgs.model_validate(args)
        params = args.backend_params()
        if "attributes" in params:
            params["attributes"] = json.dumps(params["attributes"], ensure_ascii=False)
        return ShopPage.model_validate(await self._get("/shops/search", params))

    async def _get_cached_metadata(self, key: str, path: str) -> list[dict[str, Any]]:
        now = time.monotonic()
        cached = self._metadata_cache.get(key)
        if cached is not None and self.metadata_cache_ttl > 0 and now < cached[0]:
            return cached[1]
        data = await self._get(path)
        if self.metadata_cache_ttl > 0 and isinstance(data, list):
            self._metadata_cache[key] = (now + self.metadata_cache_ttl, data)
        return data

    async def get_catalog_metadata(self, kind: str = "all") -> CatalogMetadata:
        metadata: dict[str, Any] = {"categories": [], "brands": []}
        if kind in ("all", "categories"):
            metadata["categories"] = await self._get_cached_metadata("categories", "/categories")
        if kind in ("all", "brands"):
            metadata["brands"] = await self._get_cached_metadata("brands", "/brands")
        return CatalogMetadata.model_validate(metadata)

    async def get_recommendations(
        self,
        args: RecommendationsArgs,
        *,
        access_token: str | None = None,
    ) -> RecommendationResult:
        if args.mode == "similar":
            payload = await self._post(
                "/recommendations/items",
                {
                    "seed_product_ids": [str(pid) for pid in (args.seed_product_ids or [])],
                    "limit": args.limit,
                },
            )
            return RecommendationResult.model_validate(payload)
        headers = self._auth_headers(access_token, "Personal recommendations")
        payload = await self._get(
            "/recommendations/customer/me",
            params={"limit": args.limit},
            headers=headers,
        )
        return RecommendationResult.model_validate(payload)

    async def get_cart(self, *, access_token: str | None = None) -> CartSummary:
        headers = self._auth_headers(access_token, "Cart lookup")
        payload = await self._get("/cart", headers=headers)
        return CartSummary.model_validate(payload)

    async def get_orders(
        self,
        args: MyOrdersArgs,
        *,
        access_token: str | None = None,
    ) -> OrderPage:
        headers = self._auth_headers(access_token, "Order lookup")
        payload = await self._get(
            "/orders",
            params={"page": args.page, "page_size": args.page_size},
            headers=headers,
        )
        return OrderPage.model_validate(payload)

    async def get_order_detail(
        self,
        order_id: str,
        *,
        access_token: str | None = None,
    ) -> dict[str, Any]:
        headers = self._auth_headers(access_token, "Order detail lookup")
        payload = await self._get(f"/orders/{order_id}", headers=headers)
        if not isinstance(payload, dict):
            raise CatalogUnavailable("Invalid order detail response")
        # Strip unneeded personal address details beyond city/district/ward for prompt hygiene.
        address = payload.get("shipping_address")
        sanitized_address = (
            {
                key: address[key]
                for key in ("province", "district", "ward")
                if isinstance(address, dict) and key in address
            }
            if isinstance(address, dict)
            else {}
        )
        return {
            "order": payload.get("order"),
            "shop_orders": payload.get("shop_orders", []),
            "shipping_region": sanitized_address,
        }

    async def get_addresses(self, *, access_token: str | None = None) -> list[CustomerAddress]:
        headers = self._auth_headers(access_token, "Address lookup")
        payload = await self._get("/users/me/addresses", headers=headers)
        if not isinstance(payload, list):
            raise CatalogUnavailable("Invalid addresses response")
        return [CustomerAddress.model_validate(item) for item in payload]

    async def get_checkout_quote(
        self,
        args: CheckoutQuoteArgs,
        *,
        access_token: str | None = None,
    ) -> CheckoutQuoteSummary:
        headers = self._auth_headers(access_token, "Checkout quote")
        payload = await self._post(
            "/checkout/quote",
            {
                "address_id": str(args.address_id),
                "payment_method": args.payment_method,
                "cart_item_ids": [str(item_id) for item_id in args.cart_item_ids],
            },
            headers=headers,
        )
        return CheckoutQuoteSummary.model_validate(payload)

    async def get_wishlist(self, *, access_token: str | None = None) -> list[UUID]:
        headers = self._auth_headers(access_token, "Wishlist lookup")
        payload = await self._get("/users/me/wishlists", headers=headers)
        if not isinstance(payload, list):
            raise CatalogUnavailable("Invalid wishlist response")
        return [UUID(str(item)) for item in payload]

    async def get_followed_shops(self, *, access_token: str | None = None) -> list[UUID]:
        headers = self._auth_headers(access_token, "Followed shops lookup")
        payload = await self._get("/users/me/followed-shops", headers=headers)
        if not isinstance(payload, list):
            raise CatalogUnavailable("Invalid followed shops response")
        return [UUID(str(item)) for item in payload]

    # ─── Seller read-only endpoints (with PII sanitization) ──────────────────

    @staticmethod
    def _sanitize_region(address: Any) -> dict[str, str]:
        if not isinstance(address, dict):
            return {}
        return {
            key: str(address[key])
            for key in ("province", "district", "ward")
            if address.get(key)
        }

    @staticmethod
    def _truncate_text(text: Any, limit: int) -> str:
        raw = str(text or "").strip()
        return raw if len(raw) <= limit else raw[:limit].rstrip() + "…"

    async def get_my_shops(self, *, access_token: str | None = None) -> list[SellerShopSummary]:
        headers = self._auth_headers(access_token, "Seller shops lookup")
        payload = await self._get("/seller/shops", headers=headers)
        if not isinstance(payload, list):
            raise CatalogUnavailable("Invalid seller shops response")
        return [SellerShopSummary.model_validate(item) for item in payload]

    async def get_my_seller_applications(
        self, *, access_token: str | None = None,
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
        if detail.description and len(detail.description) > 800:
            detail = detail.model_copy(
                update={"description": self._truncate_text(detail.description, 800)},
            )
        if len(detail.images) > 3:
            detail = detail.model_copy(update={"images": detail.images[:3]})
        return detail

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
        sanitized_items: list[SanitizedSellerOrder] = []
        for raw in payload["items"]:
            if not isinstance(raw, dict):
                continue
            sanitized_items.append(
                SanitizedSellerOrder(
                    id=UUID(str(raw["id"])),
                    order_id=UUID(str(raw["order_id"])),
                    order_number=str(raw.get("order_number", "")),
                    status=str(raw.get("status", "")),
                    subtotal_amount=raw["subtotal_amount"],
                    customer_name=str(raw.get("customer_name") or "Khách hàng"),
                    shipping_region=self._sanitize_region(raw.get("shipping_address")),
                    items=[
                        SanitizedSellerOrderItem.model_validate(line)
                        for line in (raw.get("items") or [])
                    ],
                )
            )
        return SanitizedSellerOrderPage(
            items=sanitized_items,
            page=int(payload["page"]),
            page_size=int(payload["page_size"]),
            total=int(payload["total"]),
            total_pages=int(payload["total_pages"]),
        )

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
        conversations: list[SanitizedShopConversation] = []
        for raw in payload:
            if not isinstance(raw, dict):
                continue
            customer_id = str(raw.get("customer_id", ""))
            raw_messages = raw.get("messages") or []
            recent_messages = raw_messages[-10:] if isinstance(raw_messages, list) else []
            conversations.append(
                SanitizedShopConversation(
                    id=UUID(str(raw["id"])),
                    shop_id=UUID(str(raw["shop_id"])),
                    shop_name=str(raw.get("shop_name") or ""),
                    customer_name=str(raw.get("customer_name") or "Khách hàng"),
                    messages=[
                        SanitizedShopMessage(
                            id=UUID(str(msg["id"])),
                            sender_role="customer" if str(msg.get("sender_id", "")) == customer_id else "shop",
                            sender_name=str(msg.get("sender_name") or ""),
                            body=self._truncate_text(msg.get("body"), 500),
                            created_at=str(msg.get("created_at") or ""),
                        )
                        for msg in recent_messages
                        if isinstance(msg, dict)
                    ],
                )
            )
        return conversations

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
        messages: list[dict[str, Any]] = []
        for msg in payload:
            if not isinstance(msg, dict):
                continue
            entry: dict[str, Any] = {
                "id": str(msg["id"]),
                "sender_name": str(msg.get("sender_name") or ""),
                "body": self._truncate_text(msg.get("body"), 600),
                "created_at": str(msg.get("created_at") or ""),
            }
            if customer_id is not None:
                entry["sender_role"] = "customer" if str(msg.get("sender_id", "")) == customer_id else "shop"
            messages.append(entry)
        return messages
