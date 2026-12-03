"""OpenAI strict JSON Schema normalization and tool argument serialization helpers."""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, ValidationError
from pydantic_core import to_jsonable_python


class ToolArgumentError(ValueError):
    """Raised when the model supplies malformed or disallowed tool arguments."""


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

    if "anyOf" in node:
        variants = [_normalize_strict_node(v) for v in node["anyOf"]]
        non_null = [v for v in variants if v != {"type": "null"}]
        has_null = len(non_null) < len(variants)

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
            if "description" in node and "description" not in merged:
                merged["description"] = node["description"]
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
    """Serialize a tool handler result (including nested Pydantic models) to compact JSON."""
    return json.dumps(
        to_jsonable_python(result, fallback=_fallback_jsonable),
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )
