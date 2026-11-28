"""Declarative agent mode profiles decoupling ChatService from hardcoded mode branches."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from app.application.prompts import SELLER_SYSTEM_PROMPT, SYSTEM_PROMPT
from app.application.response_builder import FINAL_RESPONSE_FORMAT
from app.application.tool_registry import ToolRegistry
from app.application.tools import DEFAULT_TOOL_REGISTRY, SELLER_TOOL_REGISTRY


@dataclass(frozen=True)
class AgentProfile:
    """Declarative configuration for a single assistant mode (customer, seller, guest, admin...)."""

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
) -> AgentProfileRegistry:
    """Build the default registry containing `customer` and `seller` profiles."""
    return AgentProfileRegistry([
        AgentProfile(
            mode="customer",
            system_prompt=SYSTEM_PROMPT,
            tool_registry=customer_tools or DEFAULT_TOOL_REGISTRY,
        ),
        AgentProfile(
            mode="seller",
            system_prompt=SELLER_SYSTEM_PROMPT,
            tool_registry=seller_tools or SELLER_TOOL_REGISTRY,
        ),
    ])
