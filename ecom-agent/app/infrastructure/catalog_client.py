import json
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
            params = args.backend_params()
            if "attributes" in params:
                params["attributes"] = json.dumps(params["attributes"], ensure_ascii=False)
            response = await self.client.get(f"{self.base_url}/products", params=params)
            response.raise_for_status()
            payload: dict[str, Any] = response.json()
            return [ProductCard.model_validate(item) for item in payload.get("items", [])]
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise CatalogUnavailable from exc
