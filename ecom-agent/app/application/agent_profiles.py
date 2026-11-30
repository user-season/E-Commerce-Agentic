"""Declarative agent mode profiles decoupling ChatService from hardcoded mode branches."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from app.application.prompts import (
    SELLER_SYSTEM_PROMPT,
    SYSTEM_PROMPT,
    build_customer_system_prompt,
    build_seller_system_prompt,
)
from app.application.prompts_modes import ADMIN_SYSTEM_PROMPT, GUEST_SYSTEM_PROMPT
from app.application.response_builder import FINAL_RESPONSE_FORMAT
from app.application.tool_registry import ToolRegistry
from app.application.tools import (
    ADMIN_TOOL_REGISTRY,
    CUSTOMER_ACTION_TOOL_REGISTRY,
    DEFAULT_TOOL_REGISTRY,
    GUEST_TOOL_REGISTRY,
    SELLER_ACTION_TOOL_REGISTRY,
    SELLER_TOOL_REGISTRY,
)

_CUSTOMER_HITL_ADDENDUM = (
    "When a customer explicitly asks to add an item to cart, save to wishlist, follow a shop, "
    "or cancel an eligible order, call the matching propose_* tool (using verified IDs first) "
    "so the UI renders a confirmation card. Never claim the mutation is already executed before confirmation."
)
_SELLER_HITL_ADDENDUM = (
    "When a seller explicitly asks to advance an order, reply to a review, send a drafted reply "
    "to a customer, or adjust SKU stock, call the matching propose_* tool (using verified IDs first) "
    "so Seller Center renders a confirmation card. Never claim the action is already executed before confirmation."
)


@dataclass(frozen=True)
class AgentProfile:
    """Declarative configuration for a single assistant mode (customer, seller, admin, guest)."""

    mode: str
    system_prompt: str
    tool_registry: ToolRegistry
    response_format: dict[str, Any] = field(default_factory=lambda: FINAL_RESPONSE_FORMAT)
    requires_auth: bool = True
    max_tool_rounds: int | None = None


class AgentProfileRegistry:
    """Registry mapping mode identifiers to their AgentProfile."""

    def __init__(self, profiles: Iterable[AgentProfile] | None = None) -> None:
        self._profiles: dict[str, AgentProfile] = {}
        for profile in profiles or ():
            self.register(profile)

    def register(self, profile: AgentProfile) -> None:
        if profile.mode in self._profiles:
            raise ValueError(f"Duplicate agent profile registration: {profile.mode}")
        self._profiles[profile.mode] = profile

    def get(self, mode: str) -> AgentProfile | None:
        return self._profiles.get(mode)

    def resolve(self, mode: str) -> AgentProfile:
        profile = self._profiles.get(mode)
        if profile is None:
            raise ValueError(f"Unsupported assistant mode: {mode}")
        return profile

    def modes(self) -> list[str]:
        return list(self._profiles.keys())


def build_default_profile_registry(
    *,
    customer_tools: ToolRegistry | None = None,
    seller_tools: ToolRegistry | None = None,
    include_action_proposals: bool = False,
) -> AgentProfileRegistry:
    """Build the registry containing `customer`, `seller`, `admin`, and `guest` profiles."""
    resolved_customer_tools = customer_tools or (
        CUSTOMER_ACTION_TOOL_REGISTRY if include_action_proposals else DEFAULT_TOOL_REGISTRY
    )
    resolved_seller_tools = seller_tools or (
        SELLER_ACTION_TOOL_REGISTRY if include_action_proposals else SELLER_TOOL_REGISTRY
    )
    customer_prompt = (
        build_customer_system_prompt(
            allowed_tools=resolved_customer_tools.names(),
            extra_sections=(_CUSTOMER_HITL_ADDENDUM,),
        )
        if include_action_proposals and customer_tools is None
        else SYSTEM_PROMPT
    )
    seller_prompt = (
        build_seller_system_prompt(
            allowed_tools=resolved_seller_tools.names(),
            extra_sections=(_SELLER_HITL_ADDENDUM,),
        )
        if include_action_proposals and seller_tools is None
        else SELLER_SYSTEM_PROMPT
    )

    return AgentProfileRegistry([
        AgentProfile(
            mode="customer",
            system_prompt=customer_prompt,
            tool_registry=resolved_customer_tools,
        ),
        AgentProfile(
            mode="seller",
            system_prompt=seller_prompt,
            tool_registry=resolved_seller_tools,
        ),
        AgentProfile(
            mode="admin",
            system_prompt=ADMIN_SYSTEM_PROMPT,
            tool_registry=ADMIN_TOOL_REGISTRY,
        ),
        AgentProfile(
            mode="guest",
            system_prompt=GUEST_SYSTEM_PROMPT,
            tool_registry=GUEST_TOOL_REGISTRY,
            requires_auth=False,
        ),
    ])
