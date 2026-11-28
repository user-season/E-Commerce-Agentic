"""Unit tests for the refactored modular agent abstractions and extensibility seams."""

from __future__ import annotations

import asyncio
import json
from uuid import uuid4

import httpx
import pytest
from fake_conversation_store import FakeConversationStore

from app.application.agent_profiles import (
    AgentProfile,
    AgentProfileRegistry,
    build_default_profile_registry,
)
from app.application.chat_service import AssistantUnavailable, ChatService, ConversationNotFound
from app.application.prompts import (
    CUSTOMER_PROMPT_TEMPLATE,
    SELLER_SYSTEM_PROMPT,
    SYSTEM_PROMPT,
    build_customer_system_prompt,
)
from app.application.tool_registry import ToolContext, ToolRegistry, ToolSpec
from app.application.tools import CATALOG_TOOL_REGISTRY, DEFAULT_TOOL_REGISTRY, SELLER_TOOL_REGISTRY
from app.core.config import Settings
from app.core.errors import map_service_error
from app.domain.chat import ChatResponse, ConversationState, RecentItem
from app.infrastructure.backend.sanitizer import sanitize_region, truncate_text
from app.infrastructure.catalog_client import CatalogClient, CatalogUnavailable
from app.infrastructure.conversation_store import ConversationStoreUnavailable
from app.infrastructure.llm_gateway import LLMCompletion, LLMUsage


def _settings() -> Settings:
    return Settings(
        OPENAI_API_KEY="test-key",
        OPENAI_MODEL="test-model",
        JWT_SECRET="test-secret-with-at-least-32-bytes-long",
    )


def test_conversation_state_merge_from_applies_independent_and_paired_changes():
    p1 = uuid4()
    v1 = uuid4()
    shop_id = uuid4()
    base = ConversationState(selected_product_id=uuid4(), selected_variant_id=v1)
    branch_product = base.model_copy(
        update={
            "selected_product_id": p1,
            "selected_variant_id": None,
            "recent_products": [RecentItem(id=p1, name="Phone")],
            "result_ids": [p1],
        }
    )
    branch_shop = base.model_copy(update={"active_shop_id": shop_id})

    merged = base.merge_from(base, branch_product).merge_from(base, branch_shop)
    assert merged.selected_product_id == p1
    assert merged.selected_variant_id is None
    assert merged.active_shop_id == shop_id
    assert merged.result_ids == [p1]


def test_tool_registry_subset_merge_with_overrides_and_zero_arg_rejection():
    sub = CATALOG_TOOL_REGISTRY.subset(["search_products", "get_catalog_metadata"])
    assert sub.names() == ["search_products", "get_catalog_metadata"]

    overridden = sub.require("search_products").with_overrides(
        description="Custom benchmark search",
        status_message="Custom status",
    )
    assert overridden.description == "Custom benchmark search"
    assert overridden.status_message == "Custom status"
    assert overridden.parallel_safe is False

    async def _noop(args, ctx):
        return "{}"

    reg = ToolRegistry([ToolSpec(name="zero_arg", description="No args", args_model=None, handler=_noop)])
    ctx = ToolContext(catalog=object(), state=ConversationState())
    res = asyncio.run(reg.dispatch("zero_arg", json.dumps({"extra": 1}), ctx))
    assert res.had_error is True
    assert res.error_code == "invalid_arguments"
    assert "takes no arguments" in json.loads(res.output)["message"]


def test_seller_and_customer_registries_generate_valid_strict_schemas_from_domain_models():
    for registry in (DEFAULT_TOOL_REGISTRY, SELLER_TOOL_REGISTRY):
        for tool in registry.definitions():
            assert tool["strict"] is True
            params = tool["parameters"]
            assert params["type"] == "object"
            assert params["additionalProperties"] is False
            assert set(params["properties"]) == set(params["required"])
            assert "$defs" not in json.dumps(params)


def test_agent_profile_registry_supports_custom_modes_and_middleware_hooks():
    events: list[str] = []

    class RecordingMiddleware:
        async def before_turn(self, *, mode, message, state, input_items):
            events.append(f"before:{mode}")
            return [*input_items, {"role": "system", "content": "Page context: product=123"}]

        async def after_response(self, *, mode, response: ChatResponse, trace):
            events.append(f"after:{mode}")
            return response.model_copy(update={"answer": response.answer + " [verified]"})

    class FakeLLM:
        def __init__(self):
            self.seen_instructions = None
            self.seen_input = None

        async def complete(self, *, model, instructions, input_items, tools, text_format, **kwargs):
            self.seen_instructions = instructions
            self.seen_input = input_items
            return LLMCompletion(
                output=[],
                output_text=json.dumps({
                    "answer": "Xin chào quản trị viên",
                    "product_ids": [],
                    "shop_ids": [],
                    "compare_product_ids": [],
                    "clarification": None,
                }),
                usage=LLMUsage(input_tokens=50, output_tokens=15),
            )

    assert set(build_default_profile_registry().modes()) == {"customer", "seller"}
    profiles = AgentProfileRegistry([
        AgentProfile(
            mode="customer",
            system_prompt="Custom customer prompt",
            tool_registry=ToolRegistry(),
        ),
        AgentProfile(
            mode="seller",
            system_prompt="Custom seller prompt",
            tool_registry=ToolRegistry(),
        ),
        AgentProfile(
            mode="admin",
            system_prompt="Admin ops prompt",
            tool_registry=ToolRegistry(),
        ),
    ])
    assert set(profiles.modes()) == {"customer", "seller", "admin"}
    assert profiles.resolve("admin").system_prompt == "Admin ops prompt"

    llm = FakeLLM()
    service = ChatService(
        settings=_settings(),
        catalog=object(),
        store=FakeConversationStore(),
        llm=llm,
        profile_registry=profiles,
        middlewares=[RecordingMiddleware()],
    )
    response = asyncio.run(service.send(uuid4(), "Tóm tắt hệ thống", None, mode="customer"))
    assert llm.seen_instructions == "Custom customer prompt"
    assert llm.seen_input[-1]["content"] == "Page context: product=123"
    assert response.answer == "Xin chào quản trị viên [verified]"
    assert events == ["before:customer", "after:customer"]


def test_agent_profile_registry_rejects_duplicate_and_unknown_modes():
    reg = AgentProfileRegistry([
        AgentProfile(mode="guest", system_prompt="Guest", tool_registry=ToolRegistry()),
    ])
    with pytest.raises(ValueError, match="Duplicate agent profile"):
        reg.register(AgentProfile(mode="guest", system_prompt="Dup", tool_registry=ToolRegistry()))
    with pytest.raises(ValueError, match="Unsupported assistant mode"):
        reg.resolve("nonexistent")


def test_prompt_builder_composes_dynamic_tool_lists_and_extra_sections():
    custom = build_customer_system_prompt(
        allowed_tools=["search_products", "get_store_policy"],
        extra_sections=["Page context: customer is viewing product ABC."],
    )
    assert "search_products, and get_store_policy." in custom
    assert "Page context: customer is viewing product ABC." in custom
    assert "get_my_cart" not in custom.split("Use only the fixed read-only tools:")[1].split(".")[0]
    assert SYSTEM_PROMPT == CUSTOMER_PROMPT_TEMPLATE.render()
    assert "get_seller_analytics" in SELLER_SYSTEM_PROMPT


def test_catalog_client_exposes_domain_subclients_and_sanitizers():
    client = httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(200, json=[])))
    facade = CatalogClient(client, "http://backend/api/v1")
    assert facade.public is not None
    assert facade.customer is not None
    assert facade.seller is not None
    assert sanitize_region({"province": "HCM", "street": "123 Secret", "phone": "0909"}) == {
        "province": "HCM"
    }
    assert truncate_text("abcdef", 4) == "abcd…"


def test_map_service_error_covers_all_known_exceptions():
    assert map_service_error(ConversationNotFound()) == (404, "Conversation not found")
    assert map_service_error(ValueError("bad")) == (502, "Assistant returned an invalid tool request")
    assert map_service_error(CatalogUnavailable()) == (503, "Product catalog is temporarily unavailable")
    assert map_service_error(ConversationStoreUnavailable()) == (
        503,
        "Conversation storage is temporarily unavailable",
    )
    assert map_service_error(AssistantUnavailable("down")) == (
        503,
        "Assistant is temporarily unavailable",
    )
    assert map_service_error(RuntimeError("boom"), include_runtime_error=False) is None
    assert map_service_error(RuntimeError("boom"), include_runtime_error=True) == (
        503,
        "Assistant is temporarily unavailable",
    )
