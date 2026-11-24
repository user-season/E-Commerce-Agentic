import json
from typing import Any

import httpx

from app.domain.chat import (
    CatalogMetadata,
    CatalogPage,
    ProductDetail,
    RecommendationResult,
    RecommendationsArgs,
    ReviewPage,
    SearchProductsArgs,
    ShopPage,
    ShopSearchArgs,
)


class CatalogUnavailable(RuntimeError):
    pass


class CatalogNotFound(RuntimeError):
    pass


class CatalogRequestError(RuntimeError):
    pass


class CatalogClient:
    def __init__(self, client: httpx.AsyncClient, base_url: str):
        self.client = client
        self.base_url = base_url.rstrip("/")

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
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
            raise CatalogUnavailable from exc
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise CatalogUnavailable from exc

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

    async def get_catalog_metadata(self, kind: str = "all") -> CatalogMetadata:
        metadata: dict[str, Any] = {"categories": [], "brands": []}
        if kind in ("all", "categories"):
            metadata["categories"] = await self._get("/categories")
        if kind in ("all", "brands"):
            metadata["brands"] = await self._get("/brands")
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
        if not access_token:
            raise CatalogRequestError("Personal recommendations require an authenticated customer token")
        payload = await self._get(
            "/recommendations/customer/me",
            params={"limit": args.limit},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        return RecommendationResult.model_validate(payload)
