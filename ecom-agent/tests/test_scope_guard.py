"""Unit tests for 3-layer off-topic scope guard (Pre-LLM gate, Prompts, and Output enforcement)."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from uuid import uuid4

from app.application.agent_profiles import build_default_profile_registry
from app.application.middlewares import (
    GuardrailsMiddleware,
    detect_off_topic_refusal,
    get_off_topic_refusal,
)
from app.application.prompts import SELLER_SYSTEM_PROMPT, SYSTEM_PROMPT
from app.application.prompts_modes import ADMIN_SYSTEM_PROMPT, GUEST_SYSTEM_PROMPT
from app.application.turn_runner import TurnRunner
from app.core.config import Settings
from app.domain.chat import ConversationState
from app.infrastructure.llm_gateway import LLMCompletion, LLMUsage
from app.infrastructure.telemetry import TurnTrace


def _settings() -> Settings:
    return Settings(
        OPENAI_API_KEY="test-key",
        OPENAI_MODEL="test-model",
        JWT_SECRET="test-secret-with-at-least-32-bytes-long",
    )


def test_layer1_blocks_obvious_off_topic_requests_without_blocking_ecommerce():
    # Obvious off-topic requests MUST be blocked with mode-specific Vietnamese refusal.
    assert detect_off_topic_refusal("Viết giúp mình code Python sắp xếp mảng", "customer") is not None
    assert detect_off_topic_refusal("Giải giúp mình phương trình bậc 2", "guest") is not None
    assert detect_off_topic_refusal("Làm giúp tôi bài thơ về mùa thu", "seller") is not None
    assert detect_off_topic_refusal("Dự báo thời tiết hôm nay ở Hà Nội", "admin") is not None
    assert detect_off_topic_refusal("123 + 456 = ?", "customer") is not None

    # Legitimate e-commerce queries mentioning overlapping words MUST NOT be blocked.
    assert detect_off_topic_refusal("Tìm mua sách lập trình Python giá dưới 200k", "customer") is None
    assert detect_off_topic_refusal("Gợi ý áo khoác đi mưa thời tiết lạnh", "guest") is None
    assert detect_off_topic_refusal("Xin chào", "customer") is None
    assert detect_off_topic_refusal("Kiểm tra đơn hàng gần nhất của tôi", "customer") is None


def test_layer1_turn_runner_short_circuits_without_calling_llm():
    class _ForbiddenLLM:
        async def complete(self, **kwargs):
            raise AssertionError("LLM must NOT be called for Layer-1 off-topic requests")

    runner = TurnRunner(
        settings=_settings(),
        llm=_ForbiddenLLM(),
        catalog=SimpleNamespace(),
        middlewares=(GuardrailsMiddleware(),),
    )
    profile = build_default_profile_registry().resolve("customer")
    events: list[dict] = []

    async def _collect(ev: dict) -> None:
        events.append(ev)

    resp, _ = asyncio.run(
        runner.execute(
            conversation_id=uuid4(),
            profile=profile,
            message="Viết code Python tính dãy fibonacci",
            history=[],
            state=ConversationState(),
            trace=TurnTrace(conversation_id="c1", model="test-model", prompt_version="v1"),
            on_event=_collect,
        )
    )
    assert resp.answer == get_off_topic_refusal("customer")
    assert resp.products == []
    assert resp.shops == []
    assert resp.pending_action is None
    assert len(events) == 1 and events[0]["event"] == "delta"


def test_layer2_all_four_mode_prompts_enforce_strict_domain_scope():
    for prompt in (SYSTEM_PROMPT, SELLER_SYSTEM_PROMPT, GUEST_SYSTEM_PROMPT, ADMIN_SYSTEM_PROMPT):
        assert "STRICT DOMAIN SCOPE" in prompt
        assert "is_off_topic=true" in prompt


def test_layer3_enforces_standard_refusal_when_llm_flags_is_off_topic():
    class _LeakyOffTopicLLM:
        async def complete(self, **kwargs):
            return LLMCompletion(
                output=[],
                output_text=json.dumps({
                    "answer": "Xin lỗi nhưng đáp án vẫn là 42...",
                    "product_ids": [],
                    "shop_ids": [],
                    "compare_product_ids": [],
                    "clarification": None,
                    "is_off_topic": True,
                }),
                usage=LLMUsage(input_tokens=10, output_tokens=10),
            )

    runner = TurnRunner(
        settings=_settings(),
        llm=_LeakyOffTopicLLM(),
        catalog=SimpleNamespace(),
        middlewares=(GuardrailsMiddleware(),),
    )
    profile = build_default_profile_registry().resolve("seller")
    resp, _ = asyncio.run(
        runner.execute(
            conversation_id=uuid4(),
            profile=profile,
            message="Ý nghĩa cuộc sống là gì?",
            history=[],
            state=ConversationState(),
            trace=TurnTrace(conversation_id="c2", model="test-model", prompt_version="v1"),
        )
    )
    assert resp.answer == get_off_topic_refusal("seller")
    assert "42" not in resp.answer
    assert resp.products == []
    assert resp.pending_action is None
