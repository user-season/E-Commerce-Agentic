import asyncio
import json

import httpx

from app.domain.chat import SearchProductsArgs
from app.infrastructure.catalog_client import CatalogClient


def test_catalog_client_calls_only_products_and_maps_backend_card():
    asyncio.run(_assert_catalog_client_response())


async def _assert_catalog_client_response():
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v1/products"
        assert request.url.params["search"] == "phone"
        assert json.loads(request.url.params["attributes"]) == {"color": "đen", "size": "M"}
        return httpx.Response(200, json={"items": [{
            "id": "8dc95357-5e32-4bcc-9f00-bc7cad8fbdbf",
            "name": "Phone X", "slug": "phone-x",
            "category_id": "5d2d187c-bc5c-42c3-9fa1-c6be6aee91ef",
            "min_price": "1500000", "average_rating": 4.5,
            "review_count": 8, "sold_count": 12, "thumbnail_url": None,
            "selected_variant": {"id": "f6a3434a-84e4-47b4-8c8e-c1f19ce918ad",
                                  "price": "1500000", "available_quantity": 2},
        }]})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    catalog = CatalogClient(client, "http://backend/api/v1")
    products = await catalog.search(SearchProductsArgs(
        search="phone", attributes={"color": "đen", "size": "M"},
    ))
    assert products[0].name == "Phone X"
    assert products[0].min_price == 1500000
    await client.aclose()
