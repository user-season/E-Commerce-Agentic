"""Unit tests for single-conversation rolling semantic summary & pinned facts."""

from __future__ import annotations

import asyncio
import json

from app.application.middlewares import HistoryCompactorMiddleware
from app.application.summarizer import ConversationSummarizer
from app.domain.chat import ConversationState, StoredMessage
from app.infrastructure.llm_gateway import LLMCompletion, LLMGatewayError, LLMUsage


def test_summarizer_triggers_only_when_dropped_messages_reach_batch_size():
    calls: list[str] = []

    class _FakeLLM:
        async def complete(self, **kwargs):
            calls.append(kwargs["input_items"][0]["content"])
            return LLMCompletion(
                output=[],
                output_text=json.dumps({
                    "running_summary": "Khách đang tìm áo sơ mi cotton size L để tặng mẹ, ngân sách dưới 1 triệu.",
                    "pinned_facts": ["Size L", "Chất liệu cotton", "Ngân sách < 1 triệu"],
                }),
                usage=LLMUsage(input_tokens=50, output_tokens=30),
            )

    summarizer = ConversationSummarizer(_FakeLLM(), model="gpt-4o-mini", keep_recent=4, batch_size=2)

    # 2 history + 2 new = 4 total <= keep_recent (4) -> NO summary call.
    short_history = [
        StoredMessage(role="user", content="Mình mặc size L, chỉ mặc cotton"),
        StoredMessage(role="assistant", content="Đã ghi nhận size L, cotton."),
    ]
    st1 = asyncio.run(
        summarizer.maybe_summarize(
            history=short_history,
            user_message="Ngân sách dưới 1 triệu",
            answer="Mình sẽ lọc dưới 1 triệu.",
            state=ConversationState(total_messages_count=2),
        )
    )
    assert calls == []
    assert st1.total_messages_count == 4
    assert st1.running_summary == ""

    # 4 history + 2 new = 6 total -> 2 dropped >= batch_size (2) -> triggers summary!
    longer_history = [
        *short_history,
        StoredMessage(role="user", content="Ngân sách dưới 1 triệu"),
        StoredMessage(role="assistant", content="Mình sẽ lọc dưới 1 triệu."),
    ]
    st2 = asyncio.run(
        summarizer.maybe_summarize(
            history=longer_history,
            user_message="Tìm áo tặng mẹ",
            answer="Đây là các mẫu áo cotton size L dưới 1 triệu.",
            state=st1,
        )
    )
    assert len(calls) == 1
    assert "cotton" in st2.running_summary
    assert "Size L" in st2.pinned_facts
    assert st2.summarized_messages == 2
    assert st2.total_messages_count == 6


def test_summarizer_falls_back_gracefully_when_llm_fails():
    class _FailingLLM:
        async def complete(self, **kwargs):
            raise LLMGatewayError("timeout")

    summarizer = ConversationSummarizer(_FailingLLM(), model="gpt-4o-mini", keep_recent=4, batch_size=2)
    history = [
        StoredMessage(role="user", content="Mình thích màu xanh navy"),
        StoredMessage(role="assistant", content="Ok màu xanh navy"),
        StoredMessage(role="user", content="Giá dưới 500k"),
        StoredMessage(role="assistant", content="Ok dưới 500k"),
    ]
    next_state = asyncio.run(
        summarizer.maybe_summarize(
            history=history,
            user_message="Gợi ý áo",
            answer="Đây là gợi ý.",
            state=ConversationState(total_messages_count=4),
        )
    )
    assert "xanh navy" in next_state.running_summary
    assert next_state.summarized_messages == 2


def test_history_compactor_injects_persisted_summary_and_pinned_facts():
    mw = HistoryCompactorMiddleware(keep_recent=4)
    state = ConversationState(
        running_summary="Khách tìm giày chạy bộ êm chân.",
        pinned_facts=["Size 42", "Ngân sách < 2 triệu"],
    )
    items = [
        {"role": "user", "content": "msg 1"},
        {"role": "assistant", "content": "ans 1"},
        {"role": "user", "content": "mẫu nào nhẹ nhất?"},
    ]
    out = asyncio.run(
        mw.before_turn(mode="customer", message="mẫu nào nhẹ nhất?", state=state, input_items=items)
    )
    assert out[0]["role"] == "system"
    assert "Khách tìm giày chạy bộ êm chân." in out[0]["content"]
    assert "Size 42" in out[0]["content"]
