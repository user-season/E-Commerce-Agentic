import asyncio
import json
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from openai.types.responses import ResponseFunctionToolCall

from app.application.chat_service import ChatService
from app.core.config import Settings
from app.domain.chat import (
    CatalogMetadata,
    CatalogPage,
    ProductCard,
    ProductDetail,
    PublicReview,
    ReviewPage,
    ShopCard,
    ShopPage,
)

PRODUCT_ID = UUID("00000000-0000-0000-0000-000000000011")
SHOP_ID = UUID("00000000-0000-0000-0000-000000000022")
PRODUCT = ProductCard(
    id=PRODUCT_ID,
    name="Galaxy Phone",
    slug="galaxy-phone",
    category_id=UUID("00000000-0000-0000-0000-000000000033"),
    min_price=10000000,
    average_rating=4.8,
    review_count=3,
    sold_count=10,
    thumbnail_url=None,
    selected_variant={"price": "10000000", "available_quantity": 4},
)


class FakeResponses:
    def __init__(self, tool_name, arguments, selection):
        self.calls = 0
        self.inputs = []
        self.tool_name = tool_name
        self.arguments = json.dumps(arguments)
        self.selection = selection

    @asynccontextmanager
    async def stream(self, **kwargs):
        self.inputs.append(kwargs)
        self.calls += 1
        if self.calls == 1:
            output = [ResponseFunctionToolCall(
                type="function_call", name=self.tool_name, call_id="call-tool",
                arguments=self.arguments,
            )]
            text = ""
        else:
            output = []
            text = json.dumps(self.selection)
        yield SimpleNamespace(get_final_response=lambda: _final_response(output, text))


async def _final_response(output, text):
    return SimpleNamespace(output=output, output_text=text, status="completed")


class FakeStore:
    def __init__(self, state=None):
        self.state = state
        self.saved = []

    def history(self, conversation_id, owner_id, limit):
        return None if self.state is None else []

    def load_state(self, conversation_id, owner_id):
        return self.state

    def create(self, conversation_id, owner_id):
        pass

    def save_turn(self, conversation_id, owner_id, message, answer, state):
        self.saved.append((message, answer, state))

    def delete_empty(self, conversation_id, owner_id):
        pass


class FakeCatalog:
    def __init__(self, *, detail=None):
        self.detail = detail or ProductDetail(**PRODUCT.model_dump(), description="Phone details")
        self.search_calls = []
        self.detail_calls = []
        self.review_calls = []
        self.shop_calls = []
        self.metadata_calls = []

    async def search(self, args):
        self.search_calls.append(args)
        return CatalogPage(
            items=[PRODUCT], page=1, page_size=8, total=1, total_pages=1,
        )

    async def get_product_detail(self, product_id):
        self.detail_calls.append(product_id)
        return self.detail

    async def get_product_reviews(self, product_id, *, page, page_size):
        self.review_calls.append((product_id, page, page_size))
        return ReviewPage(
            average_rating=4.8, review_count=3,
            items=[PublicReview(rating=5, comment="Great phone", created_at="2026-11-20T10:00:00")],
            page=page, page_size=page_size, total=3, total_pages=1,
        )

    async def search_shops(self, args):
        self.shop_calls.append(args)
        return ShopPage(
            items=[ShopCard(id=SHOP_ID, name="Samsung Store", slug="samsung-store", status="active")],
            page=args.page, page_size=args.page_size, total=1, total_pages=1,
        )

    async def get_catalog_metadata(self, kind):
        self.metadata_calls.append(kind)
        return CatalogMetadata(categories=[{"id": "cat-1", "name": "Điện thoại"}], brands=[{"name": "Samsung"}])


def _settings():
    return Settings(OPENAI_API_KEY="test-key", JWT_SECRET="test-secret", CONVERSATION_DB_PATH=":memory:")


def _run(tool_name, arguments, selection, *, catalog=None, state=None):
    responses = FakeResponses(tool_name, arguments, selection)
    store = FakeStore(state)
    catalog = catalog or FakeCatalog()
    service = ChatService(
        settings=_settings(), openai=SimpleNamespace(responses=responses), catalog=catalog, store=store,
    )
    result = asyncio.run(service.send(uuid4(), "Tìm thông tin", None if state is None else uuid4()))
    return result, responses, catalog, store


def test_search_products_dispatch_preserves_catalog_page_for_model_and_cards():
    args = {
        "search": "Samsung", "category_id": None, "min_price": None, "max_price": None,
        "min_rating": None, "min_sold": None, "brand": None, "attributes": None,
        "in_stock": None, "clear_filters": [], "sort": "newest", "page": 1, "page_size": 8,
    }
    result, responses, catalog, store = _run(
        "search_products", args, {"answer": "Galaxy Phone phù hợp.", "product_ids": [str(PRODUCT_ID)], "shop_ids": []},
    )
    assert result.products == [PRODUCT]
    assert catalog.search_calls[0].search == "Samsung"
    assert json.loads(responses.inputs[1]["input"][-1]["output"])["total"] == 1
    assert store.saved[0][2].result_ids == [PRODUCT_ID]


def test_get_product_detail_dispatch_requires_backend_grounded_product():
    result, responses, catalog, _ = _run(
        "get_product_detail", {"product_id": str(PRODUCT_ID)},
        {"answer": "Galaxy Phone có thông tin chi tiết.", "product_ids": [str(PRODUCT_ID)], "shop_ids": []},
    )
    assert len(result.products) == 1 and result.products[0].id == PRODUCT_ID
    assert result.products[0].description == "Phone details"
    assert catalog.detail_calls == [str(PRODUCT_ID)]
    assert "Phone details" in responses.inputs[1]["input"][-1]["output"]


def test_get_product_reviews_dispatch_exposes_only_public_review_summary():
    _, responses, catalog, _ = _run(
        "get_product_reviews", {"product_id": str(PRODUCT_ID), "page": 1, "page_size": 5},
        {"answer": "Đánh giá trung bình 4.8 sao.", "product_ids": [], "shop_ids": []},
    )
    output = responses.inputs[1]["input"][-1]["output"]
    assert catalog.review_calls == [(str(PRODUCT_ID), 1, 5)]
    assert "Great phone" in output and "review_count" in output
    assert "user_id" not in output and "order_item_id" not in output


def test_search_shops_returns_only_model_selected_backend_shops():
    result, _, catalog, _ = _run(
        "search_shops", {
            "search": None, "product_search": "Samsung", "category_id": None,
            "min_price": None, "max_price": None, "min_rating": None, "min_sold": None,
            "brand": "Samsung", "attributes": None, "in_stock": None, "page": 1, "page_size": 5,
        },
        {"answer": "Có cửa hàng Samsung Store.", "product_ids": [], "shop_ids": [str(SHOP_ID)]},
    )
    assert catalog.shop_calls[0].brand == "Samsung"
    assert [shop.id for shop in result.shops] == [SHOP_ID]


def test_get_catalog_metadata_dispatch_returns_backend_metadata_to_model():
    _, responses, catalog, _ = _run(
        "get_catalog_metadata", {"kind": "all"},
        {"answer": "Danh mục có Điện thoại và thương hiệu Samsung.", "product_ids": [], "shop_ids": []},
    )
    assert catalog.metadata_calls == ["all"]
    assert "Điện thoại" in responses.inputs[1]["input"][-1]["output"]
    assert "Samsung" in responses.inputs[1]["input"][-1]["output"]


def test_final_product_and_shop_ids_not_returned_by_backend_are_discarded():
    result, _, _, _ = _run(
        "search_shops", {
            "search": None, "product_search": None, "category_id": None,
            "min_price": None, "max_price": None, "min_rating": None, "min_sold": None,
            "brand": None, "attributes": None, "in_stock": None, "page": 1, "page_size": 5,
        },
        {"answer": "Kết quả.", "product_ids": [str(uuid4())], "shop_ids": [str(uuid4())]},
    )
    assert result.products == []
    assert result.shops == []


def test_product_detail_mismatched_backend_id_is_not_returned():
    other = ProductDetail(**PRODUCT.model_dump(), description="Mismatch").model_copy(update={"id": uuid4()})
    catalog = FakeCatalog(detail=other)
    with pytest.raises(ValueError):
        _run("get_product_detail", {"product_id": str(PRODUCT_ID)},
             {"answer": "Details", "product_ids": [str(PRODUCT_ID)], "shop_ids": []}, catalog=catalog)
