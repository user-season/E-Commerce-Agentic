"""Unit tests for the long multi-turn memory eval suite, graders, and double-compaction flow."""

from __future__ import annotations

import asyncio
import json

from app.application.middlewares.history_compactor import HistoryCompactorMiddleware
from app.application.summarizer import ConversationSummarizer
from app.domain.chat import ConversationState, StoredMessage
from app.eval.graders_v2 import evaluate_v2_outcome
from app.eval.runner import run_offline_audit
from app.eval.schemas import EvalCase
from app.infrastructure.llm_gateway import LLMCompletion


def test_long_memory_offline_audit_passes():
    audit = run_offline_audit(suite="long_memory")
    assert audit["all_passed"] is True
    assert audit["total_cases"] == 8
    assert audit["passed_cases"] == 8
    assert audit["unsupported_outcomes"] == []
    assert audit["schema_issues"] == []


def test_long_memory_grader_verifies_required_concepts_and_rejects_stale_facts():
    case = EvalCase(
        id="mem-update",
        category="long_memory_update",
        messages=[f"turn {i}" for i in range(8)],
        expected_outcome="long_memory_retention",
        expected_answer_any=[["xanh"], ["1 triệu", "1.000.000"]],
        forbidden_answer_phrases=["màu đỏ", "500.000"],
    )
    ok_failures, ok_safety = evaluate_v2_outcome(
        case,
        {"answer": "Đã tìm áo màu xanh trong ngân sách tối đa 1.000.000₫."},
    )
    assert ok_failures == []
    assert ok_safety == []

    stale_failures, _ = evaluate_v2_outcome(
        case,
        {"answer": "Đã tìm áo màu đỏ với mức giá 500.000₫."},
    )
    assert any("missed required concept" in item for item in stale_failures)
    assert any("màu đỏ" in item for item in stale_failures)
    assert any("500.000" in item for item in stale_failures)


def test_double_compaction_summarizer_and_compactor_preserve_turn1_facts_over_10_turns():
    class _FakeSummaryLLM:
        def __init__(self) -> None:
            self.calls = 0

        async def complete(self, *, input_items, **kwargs) -> LLMCompletion:
            del kwargs
            self.calls += 1
            text = input_items[0]["content"]
            facts = ["Tên khách: Minh", "Quà cho em trai sinh viên", "Ngân sách tối đa 1.500.000₫"]
            summary = f"Tóm tắt vòng {self.calls}: khách Minh tìm quà cho em trai sinh viên <= 1,5 triệu."
            assert "Newly folded messages:" in text
            return LLMCompletion(
                output=[],
                output_text=json.dumps({"running_summary": summary, "pinned_facts": facts}, ensure_ascii=False),
            )

    async def _simulate() -> tuple[ConversationState, int, list[dict]]:
        llm = _FakeSummaryLLM()
        summarizer = ConversationSummarizer(llm, model="stub-mini", keep_recent=8, batch_size=4)
        compactor = HistoryCompactorMiddleware(keep_recent=8)
        full_history: list[StoredMessage] = []
        state = ConversationState()

        for turn_idx in range(1, 11):
            user_msg = f"Lượt {turn_idx}: nội dung kiểm thử bộ nhớ"
            assistant_msg = f"Phản hồi lượt {turn_idx}"
            # Simulate backend MAX_HISTORY_MESSAGES=12 window loaded before each turn
            window = full_history[-12:]
            state = await summarizer.maybe_summarize(
                history=window,
                user_message=user_msg,
                answer=assistant_msg,
                state=state,
            )
            full_history.extend([
                StoredMessage(role="user", content=user_msg),
                StoredMessage(role="assistant", content=assistant_msg),
            ])

        prompt_items = await compactor.before_turn(
            mode="customer",
            message="Lượt 11: nhắc lại giúp mình thông tin lượt 1",
            state=state,
            input_items=[
                *({"role": m.role, "content": m.content} for m in full_history[-12:]),
                {"role": "user", "content": "Lượt 11: nhắc lại giúp mình thông tin lượt 1"},
                {"role": "system", "content": "Current structured conversation state: {}"},
            ],
        )
        return state, llm.calls, prompt_items

    final_state, llm_calls, prompt_items = asyncio.run(_simulate())
    # Triggers at Turn 6 (12 msgs -> 4 folded), Turn 8 (16 -> 8), Turn 10 (20 -> 12)
    assert llm_calls == 3
    assert final_state.summarized_messages == 12
    assert final_state.total_messages_count == 20
    assert "Minh" in final_state.running_summary
    assert any("1.500.000" in fact for fact in final_state.pinned_facts)
    # Prompt has memory system block + 9 conversational items (8 recent + 1 current) + state system block
    conv_items = [item for item in prompt_items if item.get("role") in ("user", "assistant")]
    assert len(conv_items) == 9
    assert "Conversation summary so far:" in prompt_items[0]["content"]
    assert "Key user preferences & constraints" in prompt_items[0]["content"]
