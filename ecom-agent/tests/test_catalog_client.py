import asyncio
import json

import httpx
import pytest
from pydantic import ValidationError

from app.domain.catalog import RecommendationsArgs, SearchProductsArgs
from app.infrastructure.catalog_client import (
    CatalogClient,
    CatalogNotFound,
    CatalogRequestError,
    CatalogUnavailable,
)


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
        }], "page": 1, "page_size": 8, "total": 1, "total_pages": 1})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    catalog = CatalogClient(client, "http://backend/api/v1")
    products = await catalog.search(SearchProductsArgs(
        search="phone", attributes={"color": "đen", "size": "M"},
    ))
    assert products.items[0].name == "Phone X"
    assert products.items[0].min_price == 1500000
    await client.aclose()


def test_catalog_client_preserves_shop_and_page_metadata():
    async def scenario():
        async def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={
                "items": [{
                    "id": "8dc95357-5e32-4bcc-9f00-bc7cad8fbdbf",
                    "shop_id": "28c95357-5e32-4bcc-9f00-bc7cad8fbdbf",
                    "shop_name": "Phone Shop", "name": "Phone X", "slug": "phone-x",
                    "category_id": "5d2d187c-bc5c-42c3-9fa1-c6be6aee91ef",
                    "min_price": "1500000.00", "average_rating": 4.5,
                    "review_count": 8, "sold_count": 12, "thumbnail_url": None,
                    "selected_variant": {"id": "f6a3434a-84e4-47b4-8c8e-c1f19ce918ad",
                                          "price": "1500000.00", "available_quantity": 2},
                }], "page": 2, "page_size": 8, "total": 17, "total_pages": 3,
            })

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        result = await CatalogClient(client, "http://backend/api/v1").search(
            SearchProductsArgs(page=2),
        )
        await client.aclose()
        assert result.items[0].shop_name == "Phone Shop"
        assert result.page == 2 and result.total == 17 and result.total_pages == 3

    asyncio.run(scenario())


def test_catalog_client_supports_detail_reviews_shops_and_metadata():
    product_id = "8dc95357-5e32-4bcc-9f00-bc7cad8fbdbf"

    async def scenario():
        requested = []

        async def handler(request: httpx.Request) -> httpx.Response:
            requested.append((request.method, request.url.path))
            if request.url.path.endswith(f"/products/{product_id}"):
                return httpx.Response(200, json={
                    "id": product_id, "shop_id": "28c95357-5e32-4bcc-9f00-bc7cad8fbdbf",
                    "shop_name": "Phone Shop", "name": "Phone X", "slug": "phone-x",
                    "category_id": "5d2d187c-bc5c-42c3-9fa1-c6be6aee91ef",
                    "min_price": "1500000.00", "average_rating": 4.5,
                    "review_count": 8, "sold_count": 12, "thumbnail_url": None,
                    "selected_variant": {"id": "f6a3434a-84e4-47b4-8c8e-c1f19ce918ad",
                                          "price": "1500000.00", "available_quantity": 2},
                    "description": "Phone", "variants": [], "images": [],
                })
            if request.url.path.endswith(f"/reviews/product/{product_id}/summary"):
                return httpx.Response(200, json={
                    "average_rating": 4.5, "review_count": 8, "items": [],
                    "page": 1, "page_size": 5, "total": 8, "total_pages": 2,
                })
            if request.url.path.endswith("/shops/search"):
                return httpx.Response(200, json={
                    "items": [], "page": 1, "page_size": 5, "total": 0, "total_pages": 0,
                })
            if request.url.path.endswith("/shops/28c95357-5e32-4bcc-9f00-bc7cad8fbdbf"):
                return httpx.Response(200, json={
                    "id": "28c95357-5e32-4bcc-9f00-bc7cad8fbdbf",
                    "name": "Phone Shop",
                    "slug": "phone-shop",
                    "status": "active",
                    "is_on_vacation": False,
                })
            if request.url.path.endswith("/categories") or request.url.path.endswith("/brands"):
                return httpx.Response(200, json=[])
            raise AssertionError(f"Unexpected request: {request.url}")

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        catalog = CatalogClient(client, "http://backend/api/v1")
        detail = await catalog.get_product_detail(product_id)
        reviews = await catalog.get_product_reviews(product_id, page=1, page_size=5)
        shops = await catalog.search_shops({"brand": "Samsung", "page": 1, "page_size": 5})
        shop_detail = await catalog.get_shop_detail("28c95357-5e32-4bcc-9f00-bc7cad8fbdbf")
        metadata = await catalog.get_catalog_metadata("all")
        await client.aclose()

        assert detail.name == "Phone X"
        assert reviews.average_rating == 4.5 and reviews.review_count == 8
        assert shops.total == 0
        assert shop_detail.name == "Phone Shop"
        assert metadata.categories == [] and metadata.brands == []
        assert requested == [
            ("GET", f"/api/v1/products/{product_id}"),
            ("GET", f"/api/v1/reviews/product/{product_id}/summary"),
            ("GET", "/api/v1/shops/search"),
            ("GET", "/api/v1/shops/28c95357-5e32-4bcc-9f00-bc7cad8fbdbf"),
            ("GET", "/api/v1/categories"),
            ("GET", "/api/v1/brands"),
        ]

    asyncio.run(scenario())


def test_catalog_client_rejects_product_pages_without_pagination_metadata():
    async def scenario():
        async def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"items": []})

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        catalog = CatalogClient(client, "http://backend/api/v1")
        try:
            with pytest.raises(ValidationError):
                await catalog.search(SearchProductsArgs(page=2))
        finally:
            await client.aclose()

    asyncio.run(scenario())


def test_new_catalog_methods_raise_for_bad_backend_responses():
    async def scenario():
        async def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(503, json={"detail": "unavailable"})

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        catalog = CatalogClient(client, "http://backend/api/v1")
        try:
            with pytest.raises(CatalogUnavailable):
                await catalog.get_product_detail("8dc95357-5e32-4bcc-9f00-bc7cad8fbdbf")
        finally:
            await client.aclose()

    asyncio.run(scenario())


def test_catalog_client_distinguishes_not_found_and_client_errors():
    async def scenario():
        async def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/missing"):
                return httpx.Response(404, json={"detail": "Not found"})
            return httpx.Response(422, json={"detail": "Validation error"})

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        catalog = CatalogClient(client, "http://backend/api/v1")
        try:
            with pytest.raises(CatalogNotFound):
                await catalog.get_product_detail("missing")
            with pytest.raises(CatalogRequestError):
                await catalog.get_product_detail("bad")
        finally:
            await client.aclose()

    asyncio.run(scenario())


def test_catalog_client_fetches_personal_and_similar_recommendations():
    product_id = "8dc95357-5e32-4bcc-9f00-bc7cad8fbdbf"

    async def scenario():
        seen = []
        product_payload = {
            "id": product_id,
            "name": "Phone X",
            "slug": "phone-x",
            "category_id": "5d2d187c-bc5c-42c3-9fa1-c6be6aee91ef",
            "min_price": "1500000",
            "average_rating": 4.5,
            "review_count": 8,
            "sold_count": 12,
            "thumbnail_url": None,
            "selected_variant": {"id": "f6a3434a-84e4-47b4-8c8e-c1f19ce918ad", "price": "1500000", "available_quantity": 2},
        }

        async def handler(request: httpx.Request) -> httpx.Response:
            seen.append((request.method, request.url.path, request.headers.get("authorization")))
            return httpx.Response(200, json={
                "model_version": "rec-v1",
                "strategy": "hybrid",
                "items": [{
                    "product_id": product_id,
                    "score": 0.9,
                    "reasons": ["frequently_bought_together"],
                    "product": product_payload,
                }],
            })

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        catalog = CatalogClient(client, "http://backend/api/v1")
        try:
            personal = await catalog.get_recommendations(
                RecommendationsArgs(mode="personal", limit=4),
                access_token="jwt-token-123",
            )
            similar = await catalog.get_recommendations(
                RecommendationsArgs(mode="similar", seed_product_ids=[product_id], limit=4),
            )
        finally:
            await client.aclose()

        assert personal.items[0].product.name == "Phone X"
        assert similar.strategy == "hybrid"
        assert seen == [
            ("GET", "/api/v1/recommendations/customer/me", "Bearer jwt-token-123"),
            ("POST", "/api/v1/recommendations/items", None),
        ]

    asyncio.run(scenario())
