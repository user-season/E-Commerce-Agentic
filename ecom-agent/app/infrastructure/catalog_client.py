from typing import Any

import httpx

from app.domain.chat import ProductCard, SearchProductsArgs


class CatalogUnavailable(RuntimeError):
    pass


class CatalogClient:
    def __init__(self, client: httpx.AsyncClient, base_url: str):
        self.client = client
        self.base_url = base_url.rstrip("/")

    async def search(self, args: SearchProductsArgs) -> list[ProductCard]:
        try:
            response = await self.client.get(
                f"{self.base_url}/products", params=args.backend_params()
            )
            response.raise_for_status()
            payload: dict[str, Any] = response.json()
            return [ProductCard.model_validate(item) for item in payload.get("items", [])]
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise CatalogUnavailable from exc
