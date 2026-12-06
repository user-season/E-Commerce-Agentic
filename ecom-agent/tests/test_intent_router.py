"""Tests for prompt-cache-safe default tool prefix and intent_router edge cases."""

from __future__ import annotations

import asyncio
from uuid import UUID

from app.application.agent_profiles import build_default_profile_registry
from app.application.middlewares.intent_router import (
    ORDER_TOOLS,
    POLICY_TOOLS,
    SHOPPING_TOOLS,
    scope_tools_for_message,
)
from app.application.tools import CUSTOMER_ACTION_TOOL_REGISTRY
from app.application.turn_runner import TurnRunner
from app.core.config import Settings
from app.domain.chat import ConversationState, RecentItem
from app.infrastructure.llm_gateway import LLMCompletion, LLMUsage
from app.infrastructure.telemetry import TurnTrace


class _CapturingLLM:
    def __init__(self) -> None:
        self.tool_name_batches: list[list[str]] = []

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
        del model, instructions, input_items, text_format, tool_choice, on_text_delta
        self.tool_name_batches.append([tool["name"] for tool in tools])
        return LLMCompletion(
            output=[],
            output_text='{"answer":"Đã kiểm tra.","product_ids":[],"shop_ids":[],"compare_product_ids":[],"clarification":null,"is_off_topic":false}',
            usage=LLMUsage(input_tokens=100, output_tokens=20, cached_tokens=80),
        )


def test_intent_routing_disabled_by_default_to_preserve_prompt_cache() -> None:
    settings = Settings(
        OPENAI_API_KEY="test-key",
        OPENAI_MODEL="gpt-5-mini",
        BACKEND_API_URL="http://localhost:8000/api/v1",
        JWT_SECRET="secret",
        AGENT_API_KEY="agent-key",
    )
    assert settings.ENABLE_INTENT_ROUTING is False


def test_turn_runner_keeps_identical_tool_prefix_across_diverse_customer_turns() -> None:
    settings = Settings(
        OPENAI_API_KEY="test-key",
        OPENAI_MODEL="gpt-5-mini",
        BACKEND_API_URL="http://localhost:8000/api/v1",
        JWT_SECRET="secret",
        AGENT_API_KEY="agent-key",
    )
    llm = _CapturingLLM()
    runner = TurnRunner(
        settings=settings,
        llm=llm,
        catalog=object(),
        enable_intent_routing=settings.ENABLE_INTENT_ROUTING,
    )
    profile = build_default_profile_registry(include_action_proposals=True).resolve("customer")
    state = ConversationState()

    async def _run() -> None:
        for msg in (
            "Chính sách đổi trả như thế nào?",
            "Phí ship của đơn mình là bao nhiêu?",
            "Tìm tai nghe chống ồn dưới 2 triệu",
        ):
            await runner.execute(
                conversation_id=UUID("00000000-0000-0000-0000-000000000001"),
                profile=profile,
                message=msg,
                history=[],
                state=state,
                trace=TurnTrace(
                    conversation_id="00000000-0000-0000-0000-000000000001",
                    mode="customer",
                    prompt_version="v2.0",
                    model="gpt-5-mini",
                ),
            )

    asyncio.run(_run())

    assert len(llm.tool_name_batches) == 3
    assert llm.tool_name_batches[0] == llm.tool_name_batches[1] == llm.tool_name_batches[2]
    assert len(llm.tool_name_batches[0]) == len(profile.tool_registry.definitions())


def test_intent_router_personal_shipping_question_keeps_cart_and_quote_tools() -> None:
    scoped = scope_tools_for_message(
        mode="customer",
        message="Phí ship của đơn mình là bao nhiêu?",
        state=ConversationState(),
        registry=CUSTOMER_ACTION_TOOL_REGISTRY,
    )
    names = {tool["name"] for tool in scoped.definitions()}
    assert "get_my_cart" in names
    assert "get_checkout_quote" in names
    assert "get_my_orders" in names
    assert "get_store_policy" in names
    assert names == set(ORDER_TOOLS)


def test_intent_router_general_policy_question_scopes_to_policy_even_after_recent_products() -> None:
    state_after_search = ConversationState(
        recent_products=[
            RecentItem(
                id=UUID("00000006-0000-0000-0007-000000000083"),
                name="Tai nghe chụp tai StudioBeat Pro",
            )
        ]
    )
    policy_scoped = scope_tools_for_message(
        mode="customer",
        message="Chính sách bảo hành đổi trả quy định thế nào?",
        state=state_after_search,
        registry=CUSTOMER_ACTION_TOOL_REGISTRY,
    )
    assert [tool["name"] for tool in policy_scoped.definitions()] == list(POLICY_TOOLS)

    order_scoped = scope_tools_for_message(
        mode="customer",
        message="Kiểm tra đơn hàng gần nhất của tôi",
        state=state_after_search,
        registry=CUSTOMER_ACTION_TOOL_REGISTRY,
    )
    assert {tool["name"] for tool in order_scoped.definitions()} == set(ORDER_TOOLS)


def test_intent_router_followup_reference_uses_recent_products_for_shopping_scope() -> None:
    state_after_search = ConversationState(
        recent_products=[
            RecentItem(
                id=UUID("00000006-0000-0000-0007-000000000083"),
                name="Tai nghe chụp tai StudioBeat Pro",
            )
        ]
    )
    followup_scoped = scope_tools_for_message(
        mode="customer",
        message="Lọc dưới 2 triệu và xem cái đầu tiên",
        state=state_after_search,
        registry=CUSTOMER_ACTION_TOOL_REGISTRY,
    )
    assert {tool["name"] for tool in followup_scoped.definitions()} == set(SHOPPING_TOOLS)


def test_intent_router_leaves_non_customer_modes_untouched() -> None:
    scoped = scope_tools_for_message(
        mode="seller",
        message="Chính sách đổi trả như thế nào?",
        state=ConversationState(),
        registry=CUSTOMER_ACTION_TOOL_REGISTRY,
    )
    assert scoped is CUSTOMER_ACTION_TOOL_REGISTRY
