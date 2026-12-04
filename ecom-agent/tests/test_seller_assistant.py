"""Tests for Seller Assistant tools, PII sanitization, mode routing, and conversation isolation."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import jwt
import pytest
from fake_conversation_store import FakeConversationStore as ConversationStore
from fastapi.testclient import TestClient

from app.application.chat_service import ChatService, ConversationNotFound
from app.application.prompts import SELLER_SYSTEM_PROMPT, SYSTEM_PROMPT
from app.application.tool_registry import ToolContext, serialize_tool_output
from app.application.tools import SELLER_CHAT_TOOLS, SELLER_TOOL_REGISTRY
from app.core.config import Settings
from app.domain.chat import ConversationState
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
    SellerConversationsArgs,
    SellerLowStockArgs,
    SellerOrdersArgs,
    SellerProductDetailSummary,
    SellerProductSummary,
    SellerShopSummary,
    SellerVariantSummary,
    TopSellingProductSummary,
)
from app.infrastructure.catalog_client import CatalogClient
from app.infrastructure.llm_gateway import LLMCompletion, LLMUsage
from app.main import app


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        OPENAI_API_KEY="test-key",
        OPENAI_MODEL="gpt-test",
        BACKEND_API_URL="http://backend.test/api/v1",
        JWT_SECRET="test-secret-key-for-seller-agent-1234",
        AGENT_API_KEY="test-agent-gateway-key-32-bytes-long",
    )


def _token(secret: str, user_id: UUID) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {"sub": str(user_id), "exp": now + timedelta(minutes=30), "type": "access"},
        secret,
        algorithm="HS256",
    )


class _RecordingLLM:
    def __init__(self, responses: list[LLMCompletion]):
        self._responses = list(responses)
        self.calls: list[dict] = []

    async def complete(
        self,
        *,
        model: str,
        instructions: str,
        input_items: list[dict],
        tools: list[dict],
        text_format: dict,
        tool_choice: str = "auto",
        on_text_delta=None,
    ) -> LLMCompletion:
        self.calls.append({
            "model": model,
            "instructions": instructions,
            "input_items": input_items,
            "tool_names": [t["name"] for t in tools],
            "tool_choice": tool_choice,
        })
        completion = self._responses.pop(0)
        if on_text_delta is not None and completion.output_text:
            await on_text_delta(completion.output_text)
        return completion


class _RecordingExporter:
    def __init__(self):
        self.traces = []

    def export(self, trace) -> None:
        self.traces.append(trace)


class _FakeSellerCatalog:
    def __init__(self, shop_id: UUID, product_id: UUID):
        self.shop_id = shop_id
        self.product_id = product_id

    async def get_my_shops(self, *, access_token=None):
        return [
            SellerShopSummary(
                id=self.shop_id,
                owner_id=uuid4(),
                name="NAOH Audio",
                slug="naoh-audio",
                status="active",
                is_on_vacation=False,
            )
        ]

    async def get_my_seller_applications(self, *, access_token=None):
        return [
            SellerApplicationSummary(
                id=uuid4(),
                shop_name="NAOH Audio",
                slug="naoh-audio",
                business_type="individual",
                status="approved",
            )
        ]

    async def get_seller_analytics(self, args: SellerAnalyticsArgs, *, access_token=None):
        return SellerAnalyticsSummary(
            shop_id=args.shop_id,
            shop_name="NAOH Audio",
            status="active",
            is_on_vacation=False,
            period_days=args.days,
            revenue_delivered=Decimal("15000000.00"),
            revenue_in_progress=Decimal("2500000.00"),
            total_orders=12,
            orders_by_status={
                "PENDING": 2, "CONFIRMED": 1, "PROCESSING": 0, "SHIPPED": 0, "DELIVERED": 8, "CANCELLED": 1,
            },
            cancellation_rate=0.0833,
            products_by_status={"draft": 1, "pending": 1, "approved": 5, "rejected": 1},
            low_stock_variant_count=2,
            average_rating=4.7,
            review_count=15,
            top_products=[
                TopSellingProductSummary(
                    product_id=self.product_id,
                    product_name="Tai nghe Studio",
                    units_sold=10,
                    revenue=Decimal("12000000.00"),
                )
            ],
            lowest_rated_products=[],
        )

    async def get_seller_low_stock(self, args: SellerLowStockArgs, *, access_token=None):
        return [
            LowStockVariantItem(
                product_id=self.product_id,
                product_name="Tai nghe Studio",
                product_status="approved",
                variant_id=uuid4(),
                sku="TN-BLK",
                attributes={"Màu": "Đen"},
                price=Decimal("1200000.00"),
                quantity_on_hand=3,
                quantity_reserved=1,
                available_quantity=2,
            )
        ]

    async def get_seller_products(self, args, *, access_token=None):
        return [
            SellerProductSummary(
                id=self.product_id,
                shop_id=args.shop_id,
                category_id=uuid4(),
                name="Tai nghe Studio",
                slug="tai-nghe-studio",
                status=args.status or "approved",
            )
        ]

    async def get_seller_product_detail(self, product_id: str, *, access_token=None):
        return SellerProductDetailSummary(
            id=UUID(product_id),
            shop_id=self.shop_id,
            category_id=uuid4(),
            name="Tai nghe Studio",
            slug="tai-nghe-studio",
            status="rejected",
            rejection_reason="Thiếu ảnh thật sản phẩm",
            variants=[
                SellerVariantSummary(
                    id=uuid4(),
                    sku="TN-BLK",
                    price=Decimal("1200000.00"),
                    quantity_on_hand=3,
                    quantity_reserved=1,
                    available_quantity=2,
                )
            ],
        )

    async def get_seller_orders(self, args: SellerOrdersArgs, *, access_token=None):
        return SanitizedSellerOrderPage(
            items=[
                SanitizedSellerOrder(
                    id=uuid4(),
                    order_id=uuid4(),
                    order_number="ORD-2026-001",
                    status=args.status or "PENDING",
                    subtotal_amount=Decimal("1200000.00"),
                    customer_name="Nguyễn Văn A",
                    shipping_region={"province": "TP.HCM", "district": "Quận 1"},
                    items=[
                        SanitizedSellerOrderItem(
                            product_id=self.product_id,
                            product_name="Tai nghe Studio",
                            sku_snapshot="TN-BLK",
                            unit_price=Decimal("1200000.00"),
                            quantity=1,
                            total_amount=Decimal("1200000.00"),
                        )
                    ],
                )
            ],
            page=1,
            page_size=10,
            total=1,
            total_pages=1,
        )

    async def get_seller_conversations(self, args: SellerConversationsArgs, *, access_token=None):
        return [
            SanitizedShopConversation(
                id=uuid4(),
                shop_id=args.shop_id,
                shop_name="NAOH Audio",
                customer_name="Trần Thị B",
                messages=[
                    SanitizedShopMessage(
                        id=uuid4(),
                        sender_role="customer",
                        sender_name="Trần Thị B",
                        body="Tai nghe màu đen còn hàng không shop?",
                        created_at="2026-11-25T10:00:00Z",
                    )
                ],
            )
        ]


def test_seller_tool_schemas_are_openai_strict_compliant():
    expected_order = [
        "get_my_shops",
        "get_my_seller_applications",
        "get_seller_analytics",
        "get_seller_products",
        "get_seller_product_detail",
        "get_seller_low_stock",
        "get_seller_orders",
        "get_seller_conversations",
        "get_conversation_messages",
        "get_product_reviews",
        "search_products",
        "get_catalog_metadata",
        "get_seller_policy",
    ]
    assert len(SELLER_CHAT_TOOLS) == 13
    assert SELLER_TOOL_REGISTRY.names() == expected_order
    assert [tool["name"] for tool in SELLER_CHAT_TOOLS] == expected_order

    def _assert_strict(node):
        if isinstance(node, dict):
            if node.get("type") == "object" or "properties" in node:
                assert node.get("additionalProperties") is False
                assert set(node.get("required", [])) == set(node.get("properties", {}).keys())
            for val in node.values():
                _assert_strict(val)
        elif isinstance(node, list):
            for item in node:
                _assert_strict(item)

    for tool_def in SELLER_CHAT_TOOLS:
        assert tool_def["strict"] is True
        _assert_strict(tool_def["parameters"])


def test_catalog_client_sanitizes_buyer_pii_in_seller_orders_and_inbox():
    shop_id = uuid4()
    order_part_id = uuid4()
    order_id = uuid4()
    product_id = uuid4()
    conv_id = uuid4()
    customer_id = uuid4()
    msg_id = uuid4()

    def _handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith(f"/seller/shops/{shop_id}/orders"):
            return httpx.Response(200, json={
                "items": [{
                    "id": str(order_part_id),
                    "order_id": str(order_id),
                    "shop_id": str(shop_id),
                    "status": "PENDING",
                    "subtotal_amount": "500000.00",
                    "order_number": "ORD-999",
                    "customer_name": "Lê Minh",
                    "customer_email": "secret-buyer@example.com",
                    "shipping_address": {
                        "recipient_name": "Lê Minh",
                        "recipient_phone": "0909123456",
                        "address_line": "123 Đường Bí Mật",
                        "ward": "Phường 1",
                        "district": "Quận 3",
                        "province": "TP.HCM",
                    },
                    "items": [{
                        "id": str(uuid4()),
                        "product_id": str(product_id),
                        "product_name": "Loa Mini",
                        "sku_snapshot": "LOA-01",
                        "attributes_snapshot": {"Màu": "Đen"},
                        "unit_price": "500000.00",
                        "quantity": 1,
                        "total_amount": "500000.00",
                    }],
                }],
                "page": 1,
                "page_size": 10,
                "total": 1,
                "total_pages": 1,
            })
        if request.url.path.endswith(f"/seller/shops/{shop_id}/messages/conversations"):
            return httpx.Response(200, json=[{
                "id": str(conv_id),
                "shop_id": str(shop_id),
                "shop_name": "NAOH Studio",
                "customer_id": str(customer_id),
                "customer_name": "Lê Minh",
                "customer_email": "secret-inbox@example.com",
                "messages": [{
                    "id": str(msg_id),
                    "conversation_id": str(conv_id),
                    "sender_id": str(customer_id),
                    "sender_name": "Lê Minh",
                    "body": "Shop ơi sản phẩm này còn không?",
                    "created_at": "2026-11-25T10:00:00Z",
                }],
            }])
        return httpx.Response(404)

    async def _run():
        transport = httpx.MockTransport(_handler)
        async with httpx.AsyncClient(transport=transport) as http_client:
            client = CatalogClient(http_client, "http://backend.test/api/v1")
            orders = await client.get_seller_orders(
                SellerOrdersArgs(shop_id=shop_id, status="PENDING"),
                access_token="tok",
            )
            convs = await client.get_seller_conversations(
                SellerConversationsArgs(shop_id=shop_id),
                access_token="tok",
            )
            return orders, convs

    orders, convs = asyncio.run(_run())
    serialized_orders = orders.model_dump_json()
    assert "secret-buyer@example.com" not in serialized_orders
    assert "0909123456" not in serialized_orders
    assert "123 Đường Bí Mật" not in serialized_orders
    assert orders.items[0].shipping_region == {"province": "TP.HCM", "district": "Quận 3", "ward": "Phường 1"}

    serialized_convs = json.dumps([c.model_dump(mode="json") for c in convs], ensure_ascii=False)
    assert "secret-inbox@example.com" not in serialized_convs
    assert convs[0].messages[0].sender_role == "customer"


def test_chat_service_seller_mode_tools_active_shop_and_mode_isolation(tmp_path):
    settings = _settings(tmp_path)
    store = ConversationStore()
    exporter = _RecordingExporter()
    shop_id = uuid4()
    product_id = uuid4()
    owner_id = uuid4()
    catalog = _FakeSellerCatalog(shop_id, product_id)

    fc_shops = SimpleNamespace(
        type="function_call",
        name="get_my_shops",
        arguments="{}",
        call_id="call_1",
        model_dump=lambda **kw: {"type": "function_call", "name": "get_my_shops", "arguments": "{}", "call_id": "call_1"},
    )
    fc_analytics = SimpleNamespace(
        type="function_call",
        name="get_seller_analytics",
        arguments=json.dumps({"shop_id": str(shop_id), "days": 30, "low_stock_threshold": 5}),
        call_id="call_2",
        model_dump=lambda **kw: {
            "type": "function_call",
            "name": "get_seller_analytics",
            "arguments": json.dumps({"shop_id": str(shop_id), "days": 30, "low_stock_threshold": 5}),
            "call_id": "call_2",
        },
    )
    final_json = json.dumps({
        "answer": "Doanh thu đã giao 30 ngày qua của NAOH Audio là 15.000.000₫ với 2 đơn đang chờ xác nhận.",
        "product_ids": [],
        "shop_ids": [],
        "compare_product_ids": [],
        "clarification": None,
    }, ensure_ascii=False)

    llm = _RecordingLLM([
        LLMCompletion(output=[fc_shops], output_text="", usage=LLMUsage(10, 5, 0)),
        LLMCompletion(output=[fc_analytics], output_text="", usage=LLMUsage(20, 10, 0)),
        LLMCompletion(output=[], output_text=final_json, usage=LLMUsage(30, 15, 0)),
    ])
    service = ChatService(settings, llm=llm, catalog=catalog, store=store, trace_exporter=exporter)

    response = asyncio.run(
        service.send(owner_id, "Tổng quan doanh thu 30 ngày qua", None, mode="seller", access_token="tok")
    )
    assert response.mode == "seller"
    assert "15.000.000₫" in response.answer
    assert llm.calls[0]["instructions"] == SELLER_SYSTEM_PROMPT
    assert "get_seller_analytics" in llm.calls[0]["tool_names"]
    assert "get_my_cart" not in llm.calls[0]["tool_names"]
    assert exporter.traces[-1].mode == "seller"

    # Saved state remembers active_shop_id from get_my_shops.
    saved_state = store.load_state(response.conversation_id, owner_id, mode="seller")
    assert saved_state is not None
    assert saved_state.active_shop_id == shop_id

    # Mode isolation: customer mode cannot view, continue, or delete a seller conversation.
    assert store.list_conversations(owner_id, mode="seller")[0].id == response.conversation_id
    assert store.list_conversations(owner_id, mode="customer") == []
    assert store.get_conversation(response.conversation_id, owner_id, mode="customer") is None
    assert store.delete_conversation(response.conversation_id, owner_id, mode="customer") is False

    with pytest.raises(ConversationNotFound):
        asyncio.run(
            service.send(owner_id, "Tiếp tục", response.conversation_id, mode="customer", access_token="tok")
        )


def test_route_messages_separates_customer_and_seller_endpoints_and_streaming(tmp_path):
    settings = _settings(tmp_path)
    store = ConversationStore()
    user_id = uuid4()
    seller_answer = json.dumps({
        "answer": "Hiện gian hàng có 1 SKU sắp hết hàng.",
        "product_ids": [],
        "shop_ids": [],
        "compare_product_ids": [],
        "clarification": None,
    }, ensure_ascii=False)
    customer_answer = json.dumps({
        "answer": "Xin chào khách hàng!",
        "product_ids": [],
        "shop_ids": [],
        "compare_product_ids": [],
        "clarification": None,
    }, ensure_ascii=False)

    llm = _RecordingLLM([
        LLMCompletion(output=[], output_text=seller_answer, usage=LLMUsage(5, 5, 0)),
        LLMCompletion(output=[], output_text=customer_answer, usage=LLMUsage(5, 5, 0)),
    ])
    service = ChatService(settings, llm=llm, catalog=_FakeSellerCatalog(uuid4(), uuid4()), store=store)

    from app.core.config import get_settings
    app.dependency_overrides[get_settings] = lambda: settings
    app.state.chat_service = service
    headers = {
        "Authorization": f"Bearer {_token(settings.JWT_SECRET.get_secret_value(), user_id)}",
        "X-Agent-API-Key": settings.AGENT_API_KEY.get_secret_value(),
    }
    try:
        client = TestClient(app)
        stream_res = client.post(
            "/api/v1/chat/messages/stream",
            json={"message": "Kiểm tra tồn kho", "mode": "seller"},
            headers=headers,
        )
        assert stream_res.status_code == 200
        assert "event: done" in stream_res.text
        assert '"mode": "seller"' in stream_res.text

        cust_res = client.post(
            "/api/v1/chat/messages",
            json={"message": "Xin chào"},
            headers=headers,
        )
        assert cust_res.status_code == 200
        assert cust_res.json()["mode"] == "customer"
        assert llm.calls[1]["instructions"] == SYSTEM_PROMPT

        seller_list = client.get("/api/v1/chat/conversations", params={"mode": "seller"}, headers=headers).json()
        customer_list = client.get("/api/v1/chat/conversations", params={"mode": "customer"}, headers=headers).json()
        assert len(seller_list) == 1
        assert seller_list[0]["mode"] == "seller"
        assert len(customer_list) == 1
        assert customer_list[0]["mode"] == "customer"
        assert seller_list[0]["id"] != customer_list[0]["id"]
    finally:
        app.dependency_overrides.clear()


def test_seller_list_tools_serialize_nested_pydantic_models():
    shop_id = uuid4()
    product_id = uuid4()
    catalog = _FakeSellerCatalog(shop_id, product_id)

    async def _run():
        ctx = ToolContext(catalog=catalog, state=ConversationState(), access_token="tok")

        products_res = await SELLER_TOOL_REGISTRY.dispatch(
            "get_seller_products",
            json.dumps({"shop_id": str(shop_id), "status": None, "search": None}),
            ctx,
        )
        assert not products_res.had_error
        products_payload = json.loads(products_res.output)
        assert products_payload["total"] == 1
        assert products_payload["items"][0]["id"] == str(product_id)
        assert products_payload["items"][0]["name"] == "Tai nghe Studio"

        low_stock_res = await SELLER_TOOL_REGISTRY.dispatch(
            "get_seller_low_stock",
            json.dumps({"shop_id": str(shop_id), "threshold": 5, "limit": 10}),
            ctx,
        )
        assert not low_stock_res.had_error
        low_stock_payload = json.loads(low_stock_res.output)
        assert low_stock_payload["threshold"] == 5
        assert low_stock_payload["total"] == 1
        assert low_stock_payload["items"][0]["sku"] == "TN-BLK"
        assert low_stock_payload["items"][0]["price"] == "1200000.00"

        convs_res = await SELLER_TOOL_REGISTRY.dispatch(
            "get_seller_conversations",
            json.dumps({"shop_id": str(shop_id), "limit": 10, "offset": 0}),
            ctx,
        )
        assert not convs_res.had_error
        convs_payload = json.loads(convs_res.output)
        assert convs_payload["total"] == 1
        assert convs_payload["items"][0]["shop_id"] == str(shop_id)
        assert convs_payload["items"][0]["messages"][0]["sender_role"] == "customer"

    asyncio.run(_run())

    nested = serialize_tool_output({
        "shop_id": shop_id,
        "amount": Decimal("1200000.00"),
        "wrapped": (
            SellerShopSummary(
                id=shop_id,
                owner_id=uuid4(),
                name="NAOH Audio",
                slug="naoh-audio",
                status="active",
            ),
        ),
    })
    nested_payload = json.loads(nested)
    assert nested_payload["shop_id"] == str(shop_id)
    assert nested_payload["amount"] == "1200000.00"
    assert nested_payload["wrapped"][0]["id"] == str(shop_id)
