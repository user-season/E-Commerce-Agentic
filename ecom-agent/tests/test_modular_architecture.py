"""Tests for ToolRegistry, LLMGateway abstraction, answer delta streaming, and trace telemetry."""

from __future__ import annotations

import asyncio
import json
from uuid import uuid4

import httpx
import pytest
from openai import AsyncOpenAI

from app.application.chat_service import AssistantUnavailable, ChatService
from app.application.streaming import JsonStringFieldStreamExtractor
from app.application.tool_registry import ToolContext, ToolRegistry, ToolSpec
from app.application.tools import DEFAULT_TOOL_REGISTRY
from app.core.config import Settings
from app.domain.chat import ConversationState
from app.eval.runner import run_offline_audit, summarize_traces
from app.infrastructure.conversation_store import ConversationStore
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
        CONVERSATION_DB_PATH=":memory:",
        **overrides,
    )


def test_tool_registry_generates_valid_strict_schemas_for_all_tools():
    definitions = DEFAULT_TOOL_REGISTRY.definitions()
    assert len(definitions) == 13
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
    store = ConversationStore(tmp_path / "chat.sqlite3")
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
    assert gateway.calls[0]["tools_count"] == 13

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
        store = ConversationStore(tmp_path / "chat.sqlite3")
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

    store = ConversationStore(tmp_path / "chat.sqlite3")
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
    assert audit["tool_coverage_rate"] > 0.8
    assert isinstance(audit["uncovered_tools"], list)
