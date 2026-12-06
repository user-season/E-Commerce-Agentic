"""Authenticated customer read-only backend client (cart, orders, quote, wishlist, follows)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from app.domain.customer import (
    CartSummary,
    CheckoutQuoteArgs,
    CheckoutQuoteSummary,
    CustomerAddress,
    MyOrdersArgs,
    OrderPage,
)
from app.infrastructure.backend.catalog import raise_catalog_status_error
from app.infrastructure.backend.errors import CatalogRequestError, CatalogUnavailable
from app.infrastructure.backend.sanitizer import sanitize_customer_order_detail
from app.infrastructure.http_client import BackendHttpClient


class CustomerAccountClient:
    """Read-only client for authenticated customer commerce endpoints."""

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

    async def _post(
        self,
        path: str,
        *,
        json_body: dict[str, Any],
        headers: dict[str, str],
    ) -> Any:
        return await self._http.request(
            "POST",
            path,
            json_body=json_body,
            headers=headers,
            unavailable_error=CatalogUnavailable,
            on_status_error=raise_catalog_status_error,
        )

    async def get_cart(self, *, access_token: str | None = None) -> CartSummary:
        headers = self._auth_headers(access_token, "Cart lookup")
        return CartSummary.model_validate(await self._get("/cart", headers=headers))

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
        return sanitize_customer_order_detail(payload)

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
            json_body={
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
