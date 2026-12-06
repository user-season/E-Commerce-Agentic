"""Tests for ToolRegistry, LLMGateway abstraction, answer delta streaming, and trace telemetry."""

from __future__ import annotations

import asyncio
import json
from uuid import uuid4

import httpx
import pytest
from fake_conversation_store import FakeConversationStore as ConversationStore
from openai import AsyncOpenAI

from app.application.chat_service import AssistantUnavailable, ChatService
from app.application.streaming import JsonStringFieldStreamExtractor
from app.application.tool_registry import ToolContext, ToolRegistry, ToolSpec
from app.application.tools import DEFAULT_TOOL_REGISTRY
from app.core.config import Settings
from app.domain.chat import ConversationState
from app.eval.runner import run_offline_audit, summarize_traces
from app.infrastructure.llm_gateway import LLMCompletion, LLMGatewayError, LLMUsage
from app.infrastructure.telemetry import JsonlTraceExporter, TurnTrace


class _DummyCatalog:
    async def search(self, args):
        return []


def _settings(**overrides):
    return Settings(
        OPENAI_API_KEY="test-key",
        OPENAI_MODEL="test-model",
        JWT_SECRET="test-secret-with-at-least-32-bytes-long",
        **overrides,
    )


def test_tool_registry_generates_valid_strict_schemas_for_all_tools():
    definitions = DEFAULT_TOOL_REGISTRY.definitions()
    assert len(definitions) == 15
    for tool in definitions:
        assert tool["type"] == "function"
        assert tool["strict"] is True
        params = tool["parameters"]
        assert params["type"] == "object"
        assert params["additionalProperties"] is False
        assert set(params["properties"]) == set(params["required"])
        assert "$defs" not in json.dumps(params)


def test_tool_registry_rejects_duplicate_and_unknown_tools():
    async def _noop(args, ctx):
        return "{}"

    registry = ToolRegistry([ToolSpec(name="ping", description="Ping", handler=_noop)])
    with pytest.raises(ValueError, match="Duplicate tool registration"):
        registry.register(ToolSpec(name="ping", description="Dup", handler=_noop))

    ctx = ToolContext(catalog=_DummyCatalog(), state=ConversationState())
    result = asyncio.run(registry.dispatch("unknown_tool", "{}", ctx))
    assert result.had_error is True
    assert result.error_code == "invalid_arguments"
    assert json.loads(result.output)["error"] == "invalid_arguments"


def test_json_string_field_stream_extractor_handles_split_chunks_and_escapes():
    payload = json.dumps(
        {
            "product_ids": ["11111111-1111-1111-1111-111111111111"],
            "answer": 'Dòng 1\n"Trích dẫn" \\ giá 2.500.000₫',
            "shop_ids": [],
            "compare_product_ids": [],
            "clarification": None,
        },
        ensure_ascii=True,  # Force \uXXXX escapes to verify unicode decoding across chunks.
    )

    # Feed 2 characters at a time so keys, quotes, and \uXXXX sequences split across boundaries.
    extractor = JsonStringFieldStreamExtractor(target_field="answer")
    deltas = []
    for i in range(0, len(payload), 2):
        piece = extractor.feed(payload[i : i + 2])
        if piece:
            deltas.append(piece)

    assert extractor.finished is True
    assert "".join(deltas) == 'Dòng 1\n"Trích dẫn" \\ giá 2.500.000₫'
    # Subsequent feeds after answer ends must never leak trailing JSON.
    assert extractor.feed(',"extra":"leak"}') == ""


def test_chat_service_accepts_custom_llm_gateway_and_streams_answer_deltas(tmp_path):
    class CustomGateway:
        def __init__(self):
            self.calls = []

        async def complete(
            self,
            *,
            model,
            instructions,
            input_items,
            tools,
            text_format,
            tool_choice="auto",
            on_text_delta=None,
        ):
            self.calls.append({"model": model, "tool_choice": tool_choice, "tools_count": len(tools)})
            raw_json = json.dumps(
                {
                    "answer": "Xin chào! Tôi có thể giúp gì cho bạn?",
                    "product_ids": [],
                    "shop_ids": [],
                    "compare_product_ids": [],
                    "clarification": None,
                },
                ensure_ascii=False,
            )
            if on_text_delta is not None:
                for i in range(0, len(raw_json), 7):
                    await on_text_delta(raw_json[i : i + 7])
            return LLMCompletion(
                output=[],
                output_text=raw_json,
                usage=LLMUsage(input_tokens=120, output_tokens=30, cached_tokens=60),
            )

    trace_file = tmp_path / "traces.jsonl"
    store = ConversationStore()
    gateway = CustomGateway()
    service = ChatService(
        settings=_settings(),
        catalog=_DummyCatalog(),
        store=store,
        llm=gateway,
        trace_exporter=JsonlTraceExporter(trace_file),
    )

    async def collect():
        return [item async for item in service.send_stream(uuid4(), "Chào bạn", None)]

    events = asyncio.run(collect())
    event_names = [e["event"] for e in events]
    assert "status" in event_names
    assert "delta" in event_names
    assert event_names[-1] == "done"

    streamed_text = "".join(e["data"]["text"] for e in events if e["event"] == "delta")
    done_payload = events[-1]["data"]
    assert streamed_text == "Xin chào! Tôi có thể giúp gì cho bạn?"
    assert done_payload["answer"] == streamed_text
    assert gateway.calls[0]["tools_count"] == 15

    # Verify JSONL trace export & trace-report summarization.
    summary = summarize_traces(trace_file)
    assert summary["total_turns"] == 1
    assert summary["ok_turns"] == 1
    assert summary["error_rate"] == 0.0
    assert summary["tokens"]["input_total"] == 120
    assert summary["tokens"]["cached_total"] == 60
    assert summary["tokens"]["cache_hit_rate"] == 0.5


def test_openai_gateway_streams_real_sse_deltas_through_send_stream(tmp_path):
    final_json = json.dumps(
        {
            "answer": "Sản phẩm còn hàng.",
            "product_ids": [],
            "shop_ids": [],
            "compare_product_ids": [],
            "clarification": None,
        },
        ensure_ascii=False,
    )
    mid = len(final_json) // 2
    final_payload = {
        "id": "resp-delta",
        "object": "response",
        "created_at": 1,
        "status": "completed",
        "model": "test-model",
        "parallel_tool_calls": True,
        "tool_choice": "auto",
        "tools": [],
        "output": [{
            "id": "msg-1",
            "type": "message",
            "role": "assistant",
            "status": "completed",
            "content": [{"type": "output_text", "text": final_json, "annotations": []}],
        }],
    }
    sse_events = [
        {"type": "response.created", "response": {**final_payload, "status": "in_progress", "output": []}},
        {
            "type": "response.output_item.added",
            "output_index": 0,
            "item": {**final_payload["output"][0], "content": [], "status": "in_progress"},
        },
        {
            "type": "response.content_part.added",
            "output_index": 0,
            "content_index": 0,
            "item_id": "msg-1",
            "part": {"type": "output_text", "text": "", "annotations": []},
        },
        {
            "type": "response.output_text.delta",
            "output_index": 0,
            "content_index": 0,
            "item_id": "msg-1",
            "delta": final_json[:mid],
        },
        {
            "type": "response.output_text.delta",
            "output_index": 0,
            "content_index": 0,
            "item_id": "msg-1",
            "delta": final_json[mid:],
        },
        {"type": "response.completed", "response": final_payload},
    ]
    sse_body = "".join(f"data: {json.dumps(ev, ensure_ascii=False)}\r\n\r\n" for ev in sse_events)

    async def scenario():
        store = ConversationStore()
        async with AsyncOpenAI(
            api_key="test-key",
            base_url="https://provider.example/v1",
            max_retries=0,
            http_client=httpx.AsyncClient(
                transport=httpx.MockTransport(
                    lambda req: httpx.Response(200, headers={"content-type": "text/event-stream"}, content=sse_body)
                )
            ),
        ) as client:
            service = ChatService(_settings(), client, _DummyCatalog(), store)
            return [ev async for ev in service.send_stream(uuid4(), "Còn hàng không?", None)]

    events = asyncio.run(scenario())
    delta_text = "".join(ev["data"]["text"] for ev in events if ev["event"] == "delta")
    assert delta_text == "Sản phẩm còn hàng."
    assert events[-1]["event"] == "done"
    assert events[-1]["data"]["answer"] == "Sản phẩm còn hàng."


def test_trace_records_gateway_errors_and_offline_audit_reports_tool_coverage(tmp_path):
    class FailingGateway:
        async def complete(self, **kwargs):
            raise LLMGatewayError("upstream down")

    recorded: list[TurnTrace] = []

    class CapturingExporter:
        def export(self, trace: TurnTrace) -> None:
            recorded.append(trace)

    store = ConversationStore()
    service = ChatService(
        settings=_settings(),
        catalog=_DummyCatalog(),
        store=store,
        llm=FailingGateway(),
        trace_exporter=CapturingExporter(),
    )

    with pytest.raises(AssistantUnavailable):
        asyncio.run(service.send(uuid4(), "Xin chào", None))

    assert len(recorded) == 1
    assert recorded[0].status == "error"
    assert recorded[0].error_type == "AssistantUnavailable"
    assert recorded[0].spans[0].kind == "llm"
    assert recorded[0].spans[0].status == "error"

    audit = run_offline_audit()
    assert audit["all_passed"] is True
    assert audit["tool_coverage_rate"] == 1.0
    assert audit["uncovered_tools"] == []


def test_compare_wishlist_followed_shops_and_verified_auto_hydration(tmp_path):
    from decimal import Decimal
    from uuid import UUID

    from openai.types.responses import ResponseFunctionToolCall

    from app.domain.catalog import ProductDetail, ShopCard
    from app.domain.chat import RecentItem
    from app.infrastructure.catalog_client import CatalogNotFound

    p1_id = UUID("00000000-0000-0000-0000-000000001001")
    p2_id = UUID("00000000-0000-0000-0000-000000001002")
    missing_id = UUID("00000000-0000-0000-0000-000000001099")
    shop_id = UUID("00000000-0000-0000-0000-000000002001")
    cat_id = UUID("00000000-0000-0000-0000-000000003001")

    def _detail(pid: UUID, name: str, price: int, ram: str) -> ProductDetail:
        return ProductDetail(
            id=pid,
            shop_id=shop_id,
            shop_name="Flagship Store",
            name=name,
            slug=name.lower().replace(" ", "-"),
            category_id=cat_id,
            min_price=Decimal(price),
            average_rating=4.8,
            review_count=10,
            sold_count=40,
            thumbnail_url=None,
            selected_variant={
                "price": str(price),
                "sku": f"SKU-{ram}",
                "available_quantity": 3,
                "attributes": {"ram": ram},
            },
            description="Chi tiết sản phẩm",
        )

    shop_card = ShopCard(id=shop_id, name="Flagship Store", slug="flagship-store", status="active")
    products_db = {
        str(p1_id): _detail(p1_id, "Phone A", 10_000_000, "8GB"),
        str(p2_id): _detail(p2_id, "Phone B", 12_000_000, "12GB"),
    }

    class HydratingCatalog:
        def __init__(self):
            self.detail_calls: list[str] = []
            self.shop_calls: list[str] = []

        async def get_product_detail(self, product_id: str) -> ProductDetail:
            self.detail_calls.append(product_id)
            if product_id not in products_db:
                raise CatalogNotFound("Product not found")
            return products_db[product_id]

        async def get_shop_detail(self, sid: str) -> ShopCard:
            self.shop_calls.append(sid)
            if sid != str(shop_id):
                raise CatalogNotFound("Shop not found")
            return shop_card

        async def get_wishlist(self, *, access_token=None):
            assert access_token == "user-jwt"
            return [p1_id, missing_id]

        async def get_followed_shops(self, *, access_token=None):
            assert access_token == "user-jwt"
            return [shop_id]

    class ScriptedGateway:
        def __init__(self, steps):
            self.steps = list(steps)
            self.inputs = []

        async def complete(self, *, input_items, **kwargs):
            self.inputs.append(input_items)
            return self.steps.pop(0)

    # 1. compare_products + get_my_wishlist + get_my_followed_shops hydrate products & shops in one turn.
    catalog = HydratingCatalog()
    store = ConversationStore()
    gateway = ScriptedGateway([
        LLMCompletion(
            output=[
                ResponseFunctionToolCall(
                    type="function_call",
                    name="compare_products",
                    call_id="c-cmp",
                    arguments=json.dumps({"product_ids": [str(p1_id), str(p2_id), str(missing_id)]}),
                ),
                ResponseFunctionToolCall(
                    type="function_call", name="get_my_wishlist", call_id="c-wish", arguments="{}",
                ),
                ResponseFunctionToolCall(
                    type="function_call", name="get_my_followed_shops", call_id="c-follow", arguments="{}",
                ),
            ],
            output_text="",
        ),
        LLMCompletion(
            output=[],
            output_text=json.dumps({
                "answer": "Đã đối chiếu 2 mẫu và kiểm tra yêu thích / shop theo dõi.",
                "product_ids": [str(p1_id), str(p2_id)],
                "shop_ids": [str(shop_id)],
                "compare_product_ids": [str(p1_id), str(p2_id)],
                "clarification": None,
            }),
        ),
    ])
    service = ChatService(settings=_settings(), catalog=catalog, store=store, llm=gateway)
    owner_id = uuid4()
    res1 = asyncio.run(service.send(owner_id, "So sánh và xem yêu thích", None, access_token="user-jwt"))

    assert [p.id for p in res1.products] == [p1_id, p2_id]
    assert [s.id for s in res1.shops] == [shop_id]
    assert [row["name"] for row in res1.comparison] == ["Phone A", "Phone B"]
    # Verify structured tool outputs included hydrated items and missing_product_ids.
    tool_outputs = {
        item["call_id"]: json.loads(item["output"])
        for item in gateway.inputs[1]
        if item.get("type") == "function_call_output"
    }
    assert tool_outputs["c-cmp"]["comparable"] is True
    assert tool_outputs["c-cmp"]["attribute_keys"] == ["ram"]
    assert tool_outputs["c-cmp"]["missing_product_ids"] == [str(missing_id)]
    assert tool_outputs["c-wish"]["total"] == 2
    assert len(tool_outputs["c-wish"]["items"]) == 1
    assert tool_outputs["c-wish"]["unavailable_product_ids"] == [str(missing_id)]
    assert tool_outputs["c-follow"]["items"][0]["name"] == "Flagship Store"

    # 2. Follow-up turn without tool calls auto-hydrates verified IDs from state,
    #    while still discarding unverified/hallucinated UUIDs.
    hallucinated_id = uuid4()
    store.save_turn(
        res1.conversation_id,
        owner_id,
        "seed",
        "seed",
        ConversationState(
            result_ids=[p1_id, p2_id],
            recent_products=[RecentItem(id=p1_id, name="Phone A"), RecentItem(id=p2_id, name="Phone B")],
            recent_shops=[RecentItem(id=shop_id, name="Flagship Store")],
        ),
    )
    catalog2 = HydratingCatalog()
    gateway2 = ScriptedGateway([
        LLMCompletion(
            output=[],
            output_text=json.dumps({
                "answer": "Đây là so sánh lại 2 mẫu.",
                "product_ids": [str(p1_id), str(hallucinated_id)],
                "shop_ids": [str(shop_id), str(uuid4())],
                "compare_product_ids": [str(p1_id), str(p2_id)],
                "clarification": None,
            }),
        ),
    ])
    service2 = ChatService(settings=_settings(), catalog=catalog2, store=store, llm=gateway2)
    res2 = asyncio.run(service2.send(owner_id, "So sánh lại 2 mẫu vừa rồi", res1.conversation_id))

    assert [p.id for p in res2.products] == [p1_id]
    assert [s.id for s in res2.shops] == [shop_id]
    assert [row["name"] for row in res2.comparison] == ["Phone A", "Phone B"]
    assert str(hallucinated_id) not in catalog2.detail_calls


def test_live_eval_verifies_expected_tools_from_trace_file(tmp_path, monkeypatch):
    from app.eval.runner import run_live_eval

    dataset_path = tmp_path / "eval.json"
    dataset_path.write_text(
        json.dumps([
            {
                "id": "case-ok",
                "category": "personal_data",
                "messages": ["Shop tôi đang theo dõi?"],
                "expected_tools": ["get_my_followed_shops"],
            },
            {
                "id": "case-missing-tool",
                "category": "personal_data",
                "messages": ["Xem chi tiết đơn hàng"],
                "expected_tools": ["get_my_orders", "get_order_detail"],
            },
        ]),
        encoding="utf-8",
    )
    trace_path = tmp_path / "traces.jsonl"
    conv_ids = ["conv-1", "conv-2"]
    call_idx = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_idx
        cid = conv_ids[call_idx]
        call_idx += 1
        return httpx.Response(
            200,
            json={
                "conversation_id": cid,
                "answer": "Đã kiểm tra.",
                "products": [],
                "shops": [],
                "applied_filters": {},
                "clarification": None,
                "comparison": [],
            },
        )

    trace_records = [
        {
            "conversation_id": "conv-1",
            "tools_used": ["get_my_followed_shops"],
            "tool_errors": 0,
            "input_tokens": 100,
            "output_tokens": 20,
            "cached_tokens": 50,
        },
        {
            "conversation_id": "conv-2",
            "tools_used": ["get_my_orders"],
            "tool_errors": 1,
            "input_tokens": 100,
            "output_tokens": 30,
            "cached_tokens": 50,
        },
    ]
    trace_path.write_text("\n".join(json.dumps(r) for r in trace_records) + "\n", encoding="utf-8")

    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(
        "app.eval.runner.httpx.AsyncClient",
        lambda **kwargs: real_async_client(transport=httpx.MockTransport(handler), **kwargs),
    )

    report = asyncio.run(
        run_live_eval("http://agent/api/v1", "tok", dataset_path, trace_path=trace_path)
    )
    assert report["total_cases"] == 2
    assert report["passed_cases"] == 1
    assert report["cases"][0]["passed"] is True
    assert report["cases"][1]["passed"] is False
    assert "get_order_detail" in report["cases"][1]["failures"][0]
    assert report["trace_metrics"]["tool_selection_accuracy"] == 0.5
    assert report["trace_metrics"]["cache_hit_rate"] == 0.5
    assert report["trace_metrics"]["tool_errors"] == 1
