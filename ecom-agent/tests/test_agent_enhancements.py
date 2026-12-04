import asyncio
import json
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import jwt
import pytest
from fake_conversation_store import FakeConversationStore as ConversationStore
from fastapi import FastAPI
from fastapi.testclient import TestClient
from openai.types.responses import ResponseFunctionToolCall

from app.application.chat_service import AssistantUnavailable, ChatService
from app.core.config import Settings, get_settings
from app.domain.catalog import (
    CatalogPage,
    ProductCard,
    ProductDetail,
    SearchProductsArgs,
)
from app.domain.chat import ConversationState
from app.domain.customer import (
    CartLine,
    CartSummary,
    CheckoutQuoteSummary,
    CustomerAddress,
    OrderPage,
    OrderSummary,
)
from app.eval.runner import run_offline_audit
from app.infrastructure.catalog_client import CatalogClient, CatalogUnavailable
from app.representation.api.v1.v1_routes import router

PRODUCT_1_ID = UUID("00000000-0000-0000-0000-000000000101")
PRODUCT_2_ID = UUID("00000000-0000-0000-0000-000000000102")
VARIANT_1_ID = UUID("00000000-0000-0000-0000-000000000201")
SHOP_1_ID = UUID("00000000-0000-0000-0000-000000000301")
ORDER_1_ID = UUID("00000000-0000-0000-0000-000000000401")
ADDRESS_1_ID = UUID("00000000-0000-0000-0000-000000000501")
CART_ITEM_1_ID = UUID("00000000-0000-0000-0000-000000000601")

PRODUCT_1 = ProductCard(
    id=PRODUCT_1_ID,
    shop_id=SHOP_1_ID,
    shop_name="Tech Shop",
    name="Galaxy S25",
    slug="galaxy-s25",
    category_id=UUID("00000000-0000-0000-0000-000000000010"),
    min_price=Decimal(15000000),
    average_rating=4.9,
    review_count=12,
    sold_count=50,
    thumbnail_url=None,
    selected_variant={"id": str(VARIANT_1_ID), "price": "15000000", "available_quantity": 5},
)
PRODUCT_2 = PRODUCT_1.model_copy(update={"id": PRODUCT_2_ID, "name": "iPhone 16", "slug": "iphone-16"})


async def _make_response(output, text, *, usage=None):
    return SimpleNamespace(output=output, output_text=text, status="completed", usage=usage)


class SequenceResponses:
    def __init__(self, turns):
        self.turns = list(turns)
        self.requests = []

    @asynccontextmanager
    async def stream(self, **kwargs):
        self.requests.append(kwargs)
        output, text, usage = self.turns.pop(0)
        yield SimpleNamespace(get_final_response=lambda: _make_response(output, text, usage=usage))


class RichFakeCatalog:
    def __init__(self):
        self.searches = []
        self.detail_calls = []
        self.tokens = []
        self._active_details = 0
        self.max_concurrent_details = 0

    async def search(self, args: SearchProductsArgs):
        self.searches.append(args)
        return CatalogPage(items=[PRODUCT_1], page=args.page, page_size=args.page_size, total=1, total_pages=1)

    async def get_product_detail(self, product_id: str):
        self.detail_calls.append(product_id)
        self._active_details += 1
        self.max_concurrent_details = max(self.max_concurrent_details, self._active_details)
        await asyncio.sleep(0.02)
        self._active_details -= 1
        base = PRODUCT_1 if product_id == str(PRODUCT_1_ID) else PRODUCT_2
        return ProductDetail(
            **base.model_dump(),
            description="A" * 1200,
            images=[{"url": f"https://img/{i}.png"} for i in range(6)],
            variants=[base.selected_variant],
        )

    async def get_cart(self, *, access_token=None):
        self.tokens.append(("cart", access_token))
        return CartSummary(
            items=[CartLine(
                id=CART_ITEM_1_ID, variant_id=VARIANT_1_ID, quantity=2,
                unit_price=Decimal(15000000), subtotal=Decimal(30000000),
                product_id=PRODUCT_1_ID, product_slug="galaxy-s25", product_name="Galaxy S25",
                shop_id=SHOP_1_ID, shop_name="Tech Shop", sku="SKU-1",
                attributes={"color": "đen"}, available_quantity=5,
            )],
            total=Decimal(30000000),
        )

    async def get_orders(self, args, *, access_token=None):
        self.tokens.append(("orders", access_token))
        return OrderPage(
            items=[OrderSummary(
                id=ORDER_1_ID, order_number="ORD-001", status="SHIPPING",
                total_amount=Decimal(30030000), shipping_amount=Decimal(30000),
                shipping_policy="flat_rate", items=[],
            )],
            page=args.page, page_size=args.page_size, total=1, total_pages=1,
        )

    async def get_order_detail(self, order_id: str, *, access_token=None):
        self.tokens.append(("order_detail", access_token))
        return {"order": {"id": order_id, "status": "SHIPPING"}, "shop_orders": [], "shipping_region": {"province": "HCM"}}

    async def get_addresses(self, *, access_token=None):
        self.tokens.append(("addresses", access_token))
        return [CustomerAddress(id=ADDRESS_1_ID, label="Nhà", province="HCM", is_default=True)]

    async def get_checkout_quote(self, args, *, access_token=None):
        self.tokens.append(("quote", access_token))
        return CheckoutQuoteSummary(
            subtotal_amount=Decimal(30000000),
            shipping_amount=Decimal(30000),
            total_amount=Decimal(30030000),
            shipping_policy="flat_rate",
        )

    async def get_wishlist(self, *, access_token=None):
        self.tokens.append(("wishlist", access_token))
        return [PRODUCT_1_ID]


def _settings(**overrides):
    return Settings(
        OPENAI_API_KEY="test-key",
        OPENAI_MODEL="test-model",
        JWT_SECRET="test-secret-with-at-least-32-bytes-long",
        AGENT_API_KEY="test-agent-gateway-key-32-bytes-long",
        **overrides,
    )


def test_reset_filters_and_auto_page_reset_in_search_products(tmp_path):
    store = ConversationStore()
    owner_id, conv_id = uuid4(), uuid4()
    store.create(conv_id, owner_id)
    initial_state = ConversationState(
        filters=SearchProductsArgs(search="điện thoại", brand="Samsung", max_price=Decimal(10000000), page=3),
    )
    store.save_turn(conv_id, owner_id, "cũ", "cũ", initial_state)

    # First call refines price without page -> page resets to 1, keeps brand.
    # Second call sets reset_filters=True -> clears brand/max_price and sorts best_selling.
    responses = SequenceResponses([
        (
            [ResponseFunctionToolCall(
                type="function_call", name="search_products", call_id="c1",
                arguments=json.dumps({
                    "search": None, "shop_id": None, "category_id": None,
                    "min_price": None, "max_price": 12000000, "min_rating": None,
                    "min_sold": None, "brand": None, "attributes": None, "in_stock": None,
                    "clear_filters": [], "reset_filters": False,
                    "sort": "best_selling", "page": None, "page_size": None,
                }),
            )],
            "",
            None,
        ),
        ([], json.dumps({"answer": "Đã cập nhật.", "product_ids": [str(PRODUCT_1_ID)]}), None),
        (
            [ResponseFunctionToolCall(
                type="function_call", name="search_products", call_id="c2",
                arguments=json.dumps({
                    "search": "giày chạy bộ", "shop_id": None, "category_id": None,
                    "min_price": None, "max_price": 2000000, "min_rating": None,
                    "min_sold": None, "brand": None, "attributes": None, "in_stock": None,
                    "clear_filters": [], "reset_filters": True,
                    "sort": "top_rated", "page": None, "page_size": None,
                }),
            )],
            "",
            None,
        ),
        ([], json.dumps({"answer": "Giày mới.", "product_ids": []}), None),
    ])
    catalog = RichFakeCatalog()
    service = ChatService(_settings(), SimpleNamespace(responses=responses), catalog, store)

    asyncio.run(service.send(owner_id, "Nâng lên 12 triệu bán chạy", conv_id))
    assert catalog.searches[0].page == 1
    assert catalog.searches[0].brand == "Samsung"
    assert catalog.searches[0].sort == "best_selling"

    asyncio.run(service.send(owner_id, "Đổi sang tìm giày chạy bộ dưới 2 triệu đánh giá cao", conv_id))
    assert catalog.searches[1].search == "giày chạy bộ"
    assert catalog.searches[1].brand is None
    assert catalog.searches[1].max_price == Decimal(2000000)
    assert catalog.searches[1].sort == "top_rated"
    assert catalog.searches[1].page == 1


def test_parallel_read_tools_and_detail_compaction_and_selected_variant(tmp_path):
    store = ConversationStore()
    catalog = RichFakeCatalog()
    responses = SequenceResponses([
        (
            [
                ResponseFunctionToolCall(
                    type="function_call", name="get_product_detail", call_id="d1",
                    arguments=json.dumps({"product_id": str(PRODUCT_1_ID)}),
                ),
                ResponseFunctionToolCall(
                    type="function_call", name="get_product_detail", call_id="d2",
                    arguments=json.dumps({"product_id": str(PRODUCT_2_ID)}),
                ),
            ],
            "",
            SimpleNamespace(input_tokens=100, output_tokens=20, input_tokens_details=SimpleNamespace(cached_tokens=50)),
        ),
        (
            [],
            json.dumps({
                "answer": "So sánh 2 máy.",
                "product_ids": [str(PRODUCT_1_ID), str(PRODUCT_2_ID)],
                "shop_ids": [],
                "compare_product_ids": [str(PRODUCT_1_ID), str(PRODUCT_2_ID)],
                "clarification": None,
            }),
            SimpleNamespace(input_tokens=150, output_tokens=40, input_tokens_details=None),
        ),
    ])
    service = ChatService(_settings(), SimpleNamespace(responses=responses), catalog, store)
    owner_id = uuid4()
    result = asyncio.run(service.send(owner_id, "So sánh 2 máy", None))

    assert catalog.max_concurrent_details == 2
    assert len(result.comparison) == 2
    # Tool output sent to LLM was compacted (description <= 801 chars, images <= 3)
    tool_output = json.loads(responses.requests[1]["input"][-2]["output"])
    assert len(tool_output["description"]) <= 801
    assert len(tool_output["images"]) == 3
    # State tracks selected_variant_id
    saved_state = store.load_state(result.conversation_id, owner_id)
    assert saved_state is not None
    assert saved_state.selected_variant_id == VARIANT_1_ID
    assert saved_state.prompt_context()["selected_variant_id"] == str(VARIANT_1_ID)


def test_personal_read_tools_and_policy_tool(tmp_path):
    store = ConversationStore()
    catalog = RichFakeCatalog()
    responses = SequenceResponses([
        (
            [
                ResponseFunctionToolCall(type="function_call", name="get_my_cart", call_id="t1", arguments="{}"),
                ResponseFunctionToolCall(
                    type="function_call", name="get_my_orders", call_id="t2",
                    arguments=json.dumps({"page": 1, "page_size": 5}),
                ),
                ResponseFunctionToolCall(type="function_call", name="get_my_addresses", call_id="t3", arguments="{}"),
                ResponseFunctionToolCall(type="function_call", name="get_my_wishlist", call_id="t4", arguments="{}"),
                ResponseFunctionToolCall(
                    type="function_call", name="get_store_policy", call_id="t5",
                    arguments=json.dumps({"topic": "returns"}),
                ),
            ],
            "",
            None,
        ),
        (
            [
                ResponseFunctionToolCall(
                    type="function_call", name="get_checkout_quote", call_id="t6",
                    arguments=json.dumps({
                        "address_id": str(ADDRESS_1_ID),
                        "payment_method": "COD",
                        "cart_item_ids": [str(CART_ITEM_1_ID)],
                    }),
                ),
                ResponseFunctionToolCall(
                    type="function_call", name="get_order_detail", call_id="t7",
                    arguments=json.dumps({"order_id": str(ORDER_1_ID)}),
                ),
            ],
            "",
            None,
        ),
        ([], json.dumps({"answer": "Đã kiểm tra đầy đủ thông tin của bạn.", "product_ids": []}), None),
    ])
    service = ChatService(_settings(), SimpleNamespace(responses=responses), catalog, store)
    result = asyncio.run(service.send(uuid4(), "Xem giỏ, đơn, báo giá và chính sách đổi trả", None, access_token="tok-1"))

    assert result.answer == "Đã kiểm tra đầy đủ thông tin của bạn."
    assert {name for name, _ in catalog.tokens} == {"cart", "orders", "addresses", "wishlist", "quote", "order_detail"}
    assert all(tok == "tok-1" for _, tok in catalog.tokens)
    policy_out = json.loads(responses.requests[1]["input"][-1]["output"])
    assert policy_out["policies"][0]["topic"] == "returns"
    assert policy_out["policies"][0]["source"] == "platform_policy_handbook"


def test_turn_timeout_aborts_without_saving_empty_conversation(tmp_path):
    store = ConversationStore()

    class SlowResponses:
        @asynccontextmanager
        async def stream(self, **kwargs):
            await asyncio.sleep(0.2)
            yield SimpleNamespace(get_final_response=lambda: _make_response([], "{}"))

    service = ChatService(
        _settings(TURN_TIMEOUT_SECONDS=0.05),
        SimpleNamespace(responses=SlowResponses()),
        RichFakeCatalog(),
        store,
    )
    owner_id = uuid4()
    with pytest.raises(AssistantUnavailable):
        asyncio.run(service.send(owner_id, "Chậm quá", None))
    assert store.list_conversations(owner_id) == []


def test_catalog_client_retries_transient_503_and_caches_metadata():
    async def scenario():
        calls = {"products": 0, "categories": 0, "brands": 0}

        async def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/products"):
                calls["products"] += 1
                if calls["products"] == 1:
                    return httpx.Response(503, json={"detail": "transient"})
                return httpx.Response(200, json={"items": [], "page": 1, "page_size": 8, "total": 0, "total_pages": 0})
            if request.url.path.endswith("/categories"):
                calls["categories"] += 1
                return httpx.Response(200, json=[{"id": "c1", "name": "Điện thoại"}])
            if request.url.path.endswith("/brands"):
                calls["brands"] += 1
                return httpx.Response(200, json=[{"id": "b1", "name": "Samsung"}])
            return httpx.Response(503)

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        catalog = CatalogClient(client, "http://backend/api/v1", max_retries=1, metadata_cache_ttl=60.0)
        try:
            page = await catalog.search(SearchProductsArgs(search="phone"))
            assert page.total == 0
            assert calls["products"] == 2

            await catalog.get_catalog_metadata("all")
            await catalog.get_catalog_metadata("categories")
            await catalog.get_catalog_metadata("brands")
            assert calls["categories"] == 1
            assert calls["brands"] == 1

            # POST must not retry on 503
            with pytest.raises(CatalogUnavailable):
                await catalog._post("/checkout/quote", {})
        finally:
            await client.aclose()

    asyncio.run(scenario())


def _access_token(secret: str, user_id: UUID) -> str:
    return jwt.encode(
        {"sub": str(user_id), "exp": datetime.now(UTC) + timedelta(minutes=5), "type": "access"},
        secret,
        algorithm="HS256",
    )


def test_conversation_history_and_sse_stream_endpoints(tmp_path):
    store = ConversationStore()
    catalog = RichFakeCatalog()
    responses = SequenceResponses([
        (
            [ResponseFunctionToolCall(
                type="function_call", name="get_store_policy", call_id="p1",
                arguments=json.dumps({"topic": "shipping"}),
            )],
            "",
            None,
        ),
        ([], json.dumps({"answer": "Phí ship tính theo từng shop.", "product_ids": []}), None),
    ])
    settings = _settings()
    service = ChatService(settings, SimpleNamespace(responses=responses), catalog, store)

    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[get_settings] = lambda: settings
    app.state.chat_service = service

    owner_id = uuid4()
    other_id = uuid4()
    secret = settings.JWT_SECRET.get_secret_value()
    agent_key = settings.AGENT_API_KEY.get_secret_value()
    owner_headers = {"Authorization": f"Bearer {_access_token(secret, owner_id)}", "X-Agent-API-Key": agent_key}
    other_headers = {"Authorization": f"Bearer {_access_token(secret, other_id)}", "X-Agent-API-Key": agent_key}

    with TestClient(app) as client:
        stream_resp = client.post(
            "/api/v1/chat/messages/stream",
            json={"message": "Chính sách vận chuyển thế nào?"},
            headers=owner_headers,
        )
        assert stream_resp.status_code == 200
        assert "text/event-stream" in stream_resp.headers["content-type"]
        body = stream_resp.text
        assert "event: status" in body
        assert "event: done" in body
        done_line = [line for line in body.splitlines() if line.startswith("data: ")][-1]
        done_payload = json.loads(done_line.removeprefix("data: "))
        conv_id = done_payload["conversation_id"]
        assert done_payload["answer"] == "Phí ship tính theo từng shop."

        # List conversations
        listed = client.get("/api/v1/chat/conversations", headers=owner_headers)
        assert listed.status_code == 200
        assert len(listed.json()) == 1
        assert listed.json()[0]["id"] == conv_id
        assert listed.json()[0]["message_count"] == 2

        # Owner can read detail; other user gets 404
        detail = client.get(f"/api/v1/chat/conversations/{conv_id}", headers=owner_headers)
        assert detail.status_code == 200
        assert len(detail.json()["messages"]) == 2
        assert client.get(f"/api/v1/chat/conversations/{conv_id}", headers=other_headers).status_code == 404

        # Other user cannot delete; owner deletes successfully
        assert client.delete(f"/api/v1/chat/conversations/{conv_id}", headers=other_headers).status_code == 404
        assert client.delete(f"/api/v1/chat/conversations/{conv_id}", headers=owner_headers).status_code == 204
        assert client.get("/api/v1/chat/conversations", headers=owner_headers).json() == []


def test_offline_eval_audit_passes_all_cases_and_strict_schemas():
    report = run_offline_audit()
    assert report["all_passed"] is True, report
    assert report["total_cases"] >= 30
    assert report["schema_issues"] == []
    assert "get_my_cart" in report["registered_tools"]
    assert "get_store_policy" in report["registered_tools"]
