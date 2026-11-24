import asyncio
import json
from uuid import uuid4

import httpx
import pytest
from openai import AsyncOpenAI

from app.application import chat_service
from app.core.config import Settings
from app.infrastructure.conversation_store import ConversationStore


def response_payload(status="completed", output=None, response_id="resp-test"):
    return {
        "id": response_id, "object": "response", "created_at": 1,
        "status": status, "output": output or [], "model": "test-model",
        "parallel_tool_calls": True, "tool_choice": "auto", "tools": [],
    }


def text_output(text="Xin chào!"):
    return [{
        "id": "msg-test", "type": "message", "role": "assistant", "status": "completed",
        "content": [{"type": "output_text", "text": text, "annotations": []}],
    }]


def sse_response(final=None, terminal="response.completed", *, partial=False):
    # Data-only SSE is valid; the SDK must not depend on an explicit event: line.
    events = [{"type": "response.created", "response": response_payload("in_progress")}]
    if partial:
        events.extend([
            {"type": "response.output_item.added", "output_index": 0,
             "item": {**text_output()[0], "content": [], "status": "in_progress"}},
            {"type": "response.content_part.added", "output_index": 0, "content_index": 0,
             "item_id": "msg-test", "part": text_output("")[0]["content"][0]},
            {"type": "response.output_text.delta", "output_index": 0, "content_index": 0,
             "item_id": "msg-test", "delta": "partial"},
        ])
    if final is not None:
        events.append({"type": terminal, "response": final})
    return httpx.Response(
        200, headers={"content-type": "text/event-stream"},
        content="".join(f"data: {json.dumps(event)}\r\n\r\n" for event in events),
    )


class EmptyCatalog:
    async def search(self, args):
        return []


def run_chat(tmp_path, responses, *, existing=False, catalog=None):
    async def run():
        requests = []
        store = ConversationStore(tmp_path / "chat.sqlite3")
        owner_id, conversation_id = uuid4(), uuid4()
        if existing:
            store.create(conversation_id, owner_id)
            store.save_turn(conversation_id, owner_id, "old question", "old answer")

        def handler(request):
            requests.append(json.loads(request.content))
            return responses[len(requests) - 1]

        async with AsyncOpenAI(
            api_key="test-key", base_url="https://provider.example/v1", max_retries=0,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        ) as client:
            service = chat_service.ChatService(
                Settings(OPENAI_MODEL="test-model", JWT_SECRET="test-secret"),
                client, catalog or EmptyCatalog(), store,
            )
            try:
                result = await service.send(owner_id, "Xin chào", conversation_id if existing else None)
            except (chat_service.AssistantUnavailable, ValueError, RuntimeError) as exc:
                return exc, requests, store, owner_id, conversation_id
            return result, requests, store, owner_id, result.conversation_id

    return asyncio.run(run())


def test_waits_for_completed_response_and_saves_answer(tmp_path):
    result, requests, store, owner, conversation = run_chat(
        tmp_path, [sse_response(response_payload(output=text_output(json.dumps({
            "answer": "Xin chào!", "product_ids": [],
        }))))],
    )
    assert not isinstance(result, Exception), repr(result)
    assert result.answer == "Xin chào!"
    assert requests[0]["stream"] is True
    assert [turn.content for turn in store.history(conversation, owner, 12)] == [
        "Xin chào", "Xin chào!",
    ]


def test_chat_service_keeps_no_tool_greeting_and_returns_no_products(tmp_path):
    result, requests, *_ = run_chat(tmp_path, [sse_response(response_payload(output=text_output(json.dumps({
        "answer": "Xin chào!", "product_ids": [],
    }))))])

    assert not isinstance(result, Exception), repr(result)
    assert result.answer == "Xin chào!"
    assert result.products == []
    assert len(requests) == 1


def test_streams_tool_continuation_and_sends_empty_catalog(tmp_path):
    call = {
        "id": "fc-test", "type": "function_call", "name": "search_products",
        "call_id": "call-test", "status": "completed",
        "arguments": json.dumps({"search": "phone"}),
    }
    result, requests, *_ = run_chat(tmp_path, [
        sse_response(response_payload(output=[call], response_id="resp-tool")),
        sse_response(response_payload(output=text_output(json.dumps({
            "answer": "Không tìm thấy sản phẩm.", "product_ids": [],
        })))),
    ], existing=True)
    assert not isinstance(result, Exception), repr(result)
    assert result.answer == "Không tìm thấy sản phẩm."
    assert result.products == []
    assert all(request["stream"] is True for request in requests)
    assert "previous_response_id" not in requests[1]
    assert requests[1]["input"] == [
        {"role": "user", "content": "old question"},
        {"role": "assistant", "content": "old answer"},
        {"role": "user", "content": "Xin chào"},
        {"role": "system", "content": 'Current structured conversation state: {"filters": {"sort": "newest", "page": 1, "page_size": 8}}'},
        call,
        {"type": "function_call_output", "call_id": "call-test", "output": "[]"},
    ]
    assert requests[1]["tools"] == requests[0]["tools"]
    assert requests[1]["text"] == requests[0]["text"]
    assert requests[1]["instructions"] == requests[0]["instructions"]


def test_tool_continuation_keeps_all_previous_rounds_in_context(tmp_path):
    calls = [
        {
            "id": f"fc-{index}", "type": "function_call", "name": "search_products",
            "call_id": f"call-{index}", "status": "completed",
            "arguments": json.dumps({"search": query}),
        }
        for index, query in enumerate(("phone", "case"), 1)
    ]
    result, requests, *_ = run_chat(tmp_path, [
        sse_response(response_payload(output=[calls[0]], response_id="resp-1")),
        sse_response(response_payload(output=[calls[1]], response_id="resp-2")),
        sse_response(response_payload(output=text_output(json.dumps({
            "answer": "Done.", "product_ids": [],
        })))),
    ])

    assert not isinstance(result, Exception), repr(result)
    assert result.answer == "Done."
    assert all("previous_response_id" not in request for request in requests[1:])
    state_context = {
        "role": "system",
        "content": 'Current structured conversation state: {"filters": {"sort": "newest", "page": 1, "page_size": 8}}',
    }
    assert requests[1]["input"] == [
        {"role": "user", "content": "Xin chào"},
        state_context,
        calls[0],
        {"type": "function_call_output", "call_id": "call-1", "output": "[]"},
    ]
    assert requests[2]["input"] == [
        {"role": "user", "content": "Xin chào"},
        state_context,
        calls[0],
        {"type": "function_call_output", "call_id": "call-1", "output": "[]"},
        calls[1],
        {"type": "function_call_output", "call_id": "call-2", "output": "[]"},
    ]


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("failure", ["eof", "partial_eof", "failed", "incomplete", "empty", "nonterminal"])
def test_provider_failure_never_saves_a_turn(tmp_path, existing, failure):
    if failure in {"eof", "partial_eof"}:
        upstream = sse_response(partial=failure == "partial_eof")
    elif failure in {"failed", "incomplete"}:
        upstream = sse_response(response_payload(failure), f"response.{failure}")
    elif failure == "nonterminal":
        upstream = sse_response(response_payload("in_progress", text_output("partial")))
    else:
        upstream = sse_response(response_payload(output=text_output("   ")))

    result, _, store, owner, conversation = run_chat(tmp_path, [upstream], existing=existing)
    assert isinstance(result, chat_service.AssistantUnavailable), repr(result)
    if existing:
        assert [turn.content for turn in store.history(conversation, owner, 12)] == [
            "old question", "old answer",
        ]
    else:
        with store._connect() as connection:
            assert connection.execute("SELECT COUNT(*) FROM conversations").fetchone()[0] == 0
            assert connection.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 0


def test_read_disconnect_closes_stream_without_saving_partial_answer(tmp_path):
    closed = []

    class DisconnectedStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield sse_response(partial=True).content
            raise httpx.ReadError("upstream disconnected")

        async def aclose(self):
            closed.append(True)

    upstream = httpx.Response(
        200, headers={"content-type": "text/event-stream"}, stream=DisconnectedStream(),
    )
    result, _, store, *_ = run_chat(tmp_path, [upstream])
    assert isinstance(result, chat_service.AssistantUnavailable), repr(result)
    assert closed == [True]
    with store._connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM conversations").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 0


def test_continuation_failure_does_not_save_answer(tmp_path):
    call = {
        "id": "fc-test", "type": "function_call", "name": "search_products",
        "call_id": "call-test", "arguments": "{}", "status": "completed",
    }
    result, requests, store, *_ = run_chat(tmp_path, [
        sse_response(response_payload(output=[call])), sse_response(),
    ])
    assert isinstance(result, chat_service.AssistantUnavailable), repr(result)
    assert len(requests) == 2
    with store._connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 0
