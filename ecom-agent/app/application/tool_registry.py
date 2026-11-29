"""Typed tool registry, composable subsets, and OpenAI strict JSON Schema generation."""

from __future__ import annotations

import json
import time
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field, replace
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ValidationError
from pydantic_core import to_jsonable_python

from app.domain.catalog import ProductCard, ShopCard
from app.domain.chat import ConversationState
from app.infrastructure.backend.errors import CatalogNotFound, CatalogRequestError


class ToolArgumentError(ValueError):
    """Raised when the model supplies malformed or disallowed tool arguments."""


@dataclass
class ToolContext:
    """Mutable per-turn execution context passed to tool handlers."""

    catalog: Any
    state: ConversationState
    products: dict[UUID, ProductCard] = field(default_factory=dict)
    shops: dict[UUID, ShopCard] = field(default_factory=dict)
    access_token: str | None = None

    def fork_for_parallel(self) -> ToolContext:
        """Create an isolated shallow copy of mutable grounding dicts for parallel execution."""
        return ToolContext(
            catalog=self.catalog,
            state=self.state,
            products=dict(self.products),
            shops=dict(self.shops),
            access_token=self.access_token,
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


def _resolve_refs(node: Any, defs: dict[str, Any]) -> Any:
    """Inline JSON Schema $defs references so OpenAI strict schemas stay self-contained."""
    if isinstance(node, list):
        return [_resolve_refs(item, defs) for item in node]
    if not isinstance(node, dict):
        return node
    if "$ref" in node:
        ref_name = str(node["$ref"]).rsplit("/", 1)[-1]
        resolved = _resolve_refs(defs[ref_name], defs)
        extra = {
            key: _resolve_refs(val, defs)
            for key, val in node.items()
            if key != "$ref"
        }
        return {**resolved, **extra}
    return {key: _resolve_refs(val, defs) for key, val in node.items() if key != "$defs"}


def _normalize_strict_node(node: Any) -> Any:
    """Normalize Pydantic v2 JSON Schema into OpenAI strict function-calling schema."""
    if isinstance(node, list):
        return [_normalize_strict_node(item) for item in node]
    if not isinstance(node, dict):
        return node

    # Collapse anyOf: [<schema>, {"type": "null"}] (and Decimal number/string unions).
    if "anyOf" in node:
        variants = [_normalize_strict_node(v) for v in node["anyOf"]]
        non_null = [v for v in variants if v != {"type": "null"}]
        has_null = len(non_null) < len(variants)

        # Collapse Pydantic Decimal union [number, string-pattern] into a single number schema.
        if (
            len(non_null) == 2
            and any(v.get("type") == "number" for v in non_null)
            and any(v.get("type") == "string" and "pattern" in v for v in non_null)
        ):
            non_null = [v for v in non_null if v.get("type") == "number"]

        if len(non_null) == 1:
            merged = dict(non_null[0])
            if has_null:
                base_type = merged.get("type")
                if isinstance(base_type, str):
                    merged["type"] = [base_type, "null"]
                elif isinstance(base_type, list) and "null" not in base_type:
                    merged["type"] = [*base_type, "null"]
                if "enum" in merged and None not in merged["enum"]:
                    merged["enum"] = [*merged["enum"], None]
            for meta_key in ("description",):
                if meta_key in node and meta_key not in merged:
                    merged[meta_key] = node[meta_key]
            return merged
        return {
            **{
                k: _normalize_strict_node(v)
                for k, v in node.items()
                if k not in {"anyOf", "title", "default"}
            },
            "anyOf": variants,
        }

    cleaned: dict[str, Any] = {}
    for key, value in node.items():
        if key in {"title", "default", "format"}:
            continue
        cleaned[key] = _normalize_strict_node(value)

    if cleaned.get("type") == "object" or "properties" in cleaned:
        props = cleaned.get("properties", {})
        cleaned["type"] = "object"
        cleaned["properties"] = props
        cleaned["required"] = list(props.keys())
        cleaned["additionalProperties"] = False

    return cleaned


def build_strict_parameters_schema(args_model: type[BaseModel] | None) -> dict[str, Any]:
    """Generate an OpenAI strict-mode parameters object schema from a Pydantic model."""
    if args_model is None:
        return {
            "type": "object",
            "properties": {},
            "required": [],
            "additionalProperties": False,
        }
    raw = args_model.model_json_schema()
    defs = raw.get("$defs", {})
    inlined = _resolve_refs(raw, defs)
    normalized = _normalize_strict_node(inlined)
    props = normalized.get("properties", {})
    return {
        "type": "object",
        "properties": props,
        "required": list(props.keys()),
        "additionalProperties": False,
    }


def validation_error_message(exc: ValidationError) -> str:
    parts = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", ())) or "arguments"
        parts.append(f"{loc}: {err.get('msg', 'invalid value')}")
    return "; ".join(parts) or "Invalid tool arguments"


def parse_raw_tool_arguments(raw: str, tool_name: str) -> dict[str, Any]:
    try:
        arguments = json.loads(raw) if raw and raw.strip() else {}
    except json.JSONDecodeError as exc:
        raise ToolArgumentError(f"Invalid {tool_name} JSON arguments") from exc
    if not isinstance(arguments, dict):
        raise ToolArgumentError(f"Invalid {tool_name} arguments")
    return arguments


def _fallback_jsonable(value: Any) -> Any:
    if not isinstance(value, type) and hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def serialize_tool_output(result: object) -> str:
    """Serialize a tool handler result (including nested Pydantic models) to JSON."""
    return json.dumps(
        to_jsonable_python(result, fallback=_fallback_jsonable),
        ensure_ascii=False,
        allow_nan=False,
    )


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
