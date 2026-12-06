"""Public catalog, shop search, metadata cache, and recommendation backend client."""

from __future__ import annotations

import json
import time
from typing import Any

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
from app.infrastructure.backend.errors import (
    CatalogNotFound,
    CatalogRequestError,
    CatalogUnavailable,
)
from app.infrastructure.http_client import BackendHttpClient


def raise_catalog_status_error(status_code: int, path: str, exc: httpx.HTTPStatusError) -> None:
    if status_code == 404:
        raise CatalogNotFound(f"Catalog resource not found: {path}") from exc
    if 400 <= status_code < 500:
        raise CatalogRequestError(f"Catalog rejected request ({status_code})") from exc


class PublicCatalogClient:
    """Read-only client for public catalog, shops, reviews, metadata, and recommendations."""

    def __init__(
        self,
        http: BackendHttpClient,
        *,
        metadata_cache_ttl: float = 300.0,
    ) -> None:
        self._http = http
        self.metadata_cache_ttl = max(0.0, metadata_cache_ttl)
        self._metadata_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}

    async def _get(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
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
        json_body: dict[str, Any],
        headers: dict[str, str] | None = None,
    ) -> Any:
        return await self._http.request(
            "POST",
            path,
            json_body=json_body,
            headers=headers,
            unavailable_error=CatalogUnavailable,
            on_status_error=raise_catalog_status_error,
        )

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
        self,
        product_id: str,
        *,
        page: int = 1,
        page_size: int = 5,
    ) -> ReviewPage:
        payload = await self._get(
            f"/reviews/product/{product_id}/summary",
            {"page": page, "page_size": page_size},
        )
        return ReviewPage.model_validate(payload)

    async def search_shops(self, args: ShopSearchArgs | dict[str, Any]) -> ShopPage:
        validated = ShopSearchArgs.model_validate(args)
        params = validated.backend_params()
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
        headers = self._http.bearer_headers(
            access_token,
            error_cls=CatalogRequestError,
            missing_message="Personal recommendations requires an authenticated user token",
        )
        payload = await self._get(
            "/recommendations/customer/me",
            params={"limit": args.limit},
            headers=headers,
        )
        return RecommendationResult.model_validate(payload)
