"""Typed tool registry, composable subsets, and dispatch logic."""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field, replace
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ValidationError

from app.application.tool_schema import (
    ToolArgumentError,
    build_strict_parameters_schema,
    parse_raw_tool_arguments,
    serialize_tool_output,
    validation_error_message,
)
from app.domain.actions import PendingAction
from app.domain.catalog import ProductCard, ShopCard
from app.domain.chat import ConversationState
from app.infrastructure.backend.errors import CatalogNotFound, CatalogRequestError

__all__ = [
    "ToolArgumentError",
    "ToolContext",
    "ToolDispatchResult",
    "ToolHandler",
    "ToolRegistry",
    "ToolSpec",
    "build_strict_parameters_schema",
    "parse_raw_tool_arguments",
    "serialize_tool_output",
    "validation_error_message",
]


@dataclass
class ToolContext:
    """Mutable per-turn execution context passed to tool handlers."""

    catalog: Any
    state: ConversationState
    products: dict[UUID, ProductCard] = field(default_factory=dict)
    shops: dict[UUID, ShopCard] = field(default_factory=dict)
    access_token: str | None = None
    pending_action: PendingAction | None = None

    def fork_for_parallel(self) -> ToolContext:
        """Create an isolated shallow copy of mutable grounding dicts for parallel execution."""
        return ToolContext(
            catalog=self.catalog,
            state=self.state,
            products=dict(self.products),
            shops=dict(self.shops),
            access_token=self.access_token,
            pending_action=self.pending_action,
        )


@dataclass(frozen=True)
class ToolDispatchResult:
    """Outcome of validating and executing a single tool call."""

    tool_name: str
    output: str
    had_error: bool
    duration_ms: float
    error_code: str | None = None


ToolHandler = Callable[[dict[str, Any], ToolContext], Awaitable[str]]


@dataclass(frozen=True)
class ToolSpec:
    """Declarative specification for a single assistant tool."""

    name: str
    description: str
    handler: ToolHandler
    args_model: type[BaseModel] | None = None
    status_message: str = "Đang tra cứu thông tin…"
    parallel_safe: bool = True

    def with_overrides(
        self,
        *,
        description: str | None = None,
        status_message: str | None = None,
        parallel_safe: bool | None = None,
    ) -> ToolSpec:
        """Return a copy with mode-specific metadata overrides while sharing the handler/schema."""
        return replace(
            self,
            description=description if description is not None else self.description,
            status_message=status_message if status_message is not None else self.status_message,
            parallel_safe=parallel_safe if parallel_safe is not None else self.parallel_safe,
        )

    def to_openai_tool(self) -> dict[str, Any]:
        return {
            "type": "function",
            "name": self.name,
            "description": self.description,
            "parameters": build_strict_parameters_schema(self.args_model),
            "strict": True,
        }


class ToolRegistry:
    """Registry holding allowlisted assistant tools, strict schemas, and dispatch logic."""

    def __init__(self, specs: Iterable[ToolSpec] | None = None) -> None:
        self._specs: dict[str, ToolSpec] = {}
        for spec in specs or ():
            self.register(spec)

    def register(self, spec: ToolSpec) -> None:
        if spec.name in self._specs:
            raise ValueError(f"Duplicate tool registration: {spec.name}")
        self._specs[spec.name] = spec

    def get(self, name: str) -> ToolSpec | None:
        return self._specs.get(name)

    def require(self, name: str) -> ToolSpec:
        spec = self._specs.get(name)
        if spec is None:
            raise KeyError(f"Tool not registered: {name}")
        return spec

    def specs(self) -> list[ToolSpec]:
        return list(self._specs.values())

    def names(self) -> list[str]:
        return list(self._specs.keys())

    def subset(self, names: Iterable[str]) -> ToolRegistry:
        """Create a new registry containing only the specified tool names in order."""
        return ToolRegistry(self.require(name) for name in names)

    @classmethod
    def merge(cls, *registries: ToolRegistry) -> ToolRegistry:
        """Combine multiple registries into one, preserving order and rejecting duplicates."""
        return cls(spec for registry in registries for spec in registry.specs())

    def definitions(self) -> list[dict[str, Any]]:
        return [spec.to_openai_tool() for spec in self._specs.values()]

    def definition(self, name: str) -> dict[str, Any]:
        return self.require(name).to_openai_tool()

    def status_message(self, name: str) -> str:
        spec = self._specs.get(name)
        return spec.status_message if spec else "Đang tra cứu thông tin…"

    def is_parallel_safe(self, name: str) -> bool:
        spec = self._specs.get(name)
        return bool(spec and spec.parallel_safe)

    async def dispatch(
        self,
        tool_name: str,
        raw_arguments: str,
        ctx: ToolContext,
    ) -> ToolDispatchResult:
        started = time.monotonic()
        had_error = False
        error_code: str | None = None
        try:
            spec = self._specs.get(tool_name)
            if spec is None:
                raise ToolArgumentError(f"Unsupported model tool call: {tool_name}")
            arguments = parse_raw_tool_arguments(raw_arguments, tool_name)
            if spec.args_model is None and arguments:
                raise ToolArgumentError(f"{tool_name} takes no arguments")
            output = await spec.handler(arguments, ctx)
        except ToolArgumentError as exc:
            had_error = True
            error_code = "invalid_arguments"
            output = serialize_tool_output({"error": error_code, "message": str(exc)})
        except ValidationError as exc:
            had_error = True
            error_code = "invalid_arguments"
            output = serialize_tool_output(
                {"error": error_code, "message": validation_error_message(exc)}
            )
        except CatalogNotFound as exc:
            had_error = True
            error_code = "not_found"
            output = serialize_tool_output({"error": error_code, "message": str(exc)})
        except CatalogRequestError as exc:
            had_error = True
            error_code = "invalid_request"
            output = serialize_tool_output({"error": error_code, "message": str(exc)})
        duration_ms = round((time.monotonic() - started) * 1000, 1)
        return ToolDispatchResult(
            tool_name=tool_name,
            output=output,
            had_error=had_error,
            duration_ms=duration_ms,
            error_code=error_code,
        )
