"""Lightweight structured span tracing and JSONL trace export for Recommender observability."""

from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, Protocol
from uuid import uuid4

logger = logging.getLogger(__name__)

SpanKind = Literal["llm", "tool"]

_MAX_TOOL_OUTPUT_CHARS = 4000
_MAX_TOOL_ARG_CHARS = 1000
_SENSITIVE_KEY_TOKENS = ("token", "secret", "password", "authorization", "api_key", "apikey")


def _truncate_text(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + "…[truncated]"


def _redact_obj(value: Any) -> Any:
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for k, v in value.items():
            key_lower = str(k).lower()
            if any(tok in key_lower for tok in _SENSITIVE_KEY_TOKENS):
                cleaned[str(k)] = "[REDACTED]"
            else:
                cleaned[str(k)] = _redact_obj(v)
        return cleaned
    if isinstance(value, list):
        return [_redact_obj(item) for item in value]
    if isinstance(value, str):
        return _truncate_text(value, _MAX_TOOL_ARG_CHARS)
    return value


def _sanitize_tool_arguments(raw_arguments: Any) -> Any:
    if isinstance(raw_arguments, str):
        stripped = raw_arguments.strip()
        if not stripped:
            return {}
        try:
            parsed = json.loads(stripped)
            return _redact_obj(parsed)
        except json.JSONDecodeError:
            return _truncate_text(stripped, _MAX_TOOL_ARG_CHARS)
    return _redact_obj(raw_arguments)


@dataclass
class ToolCallTrace:
    """Sanitized, bounded record of a single tool invocation for offline/live evaluation."""

    name: str
    arguments: Any
    output: str
    status: Literal["ok", "error"] = "ok"
    duration_ms: float = 0.0
    error_code: str | None = None
    output_complete: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "arguments": self.arguments,
            "output": self.output,
            "output_complete": self.output_complete,
            "status": self.status,
            "duration_ms": round(self.duration_ms, 1),
            **({"error_code": self.error_code} if self.error_code else {}),
        }


@dataclass
class SpanRecord:
    """Single timed operation (an LLM call or a tool execution) inside a chat turn."""

    span_id: str
    name: str
    kind: SpanKind
    started_offset_ms: float
    duration_ms: float
    status: Literal["ok", "error"] = "ok"
    attributes: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "span_id": self.span_id,
            "name": self.name,
            "kind": self.kind,
            "started_offset_ms": round(self.started_offset_ms, 1),
            "duration_ms": round(self.duration_ms, 1),
            "status": self.status,
            "attributes": self.attributes,
        }


class TurnTrace:
    """Collects span-level timings, token usage, and outcome for one conversation turn."""

    def __init__(
        self,
        *,
        conversation_id: str,
        prompt_version: str,
        model: str,
        mode: str = "customer",
        max_tool_output_chars: int = _MAX_TOOL_OUTPUT_CHARS,
    ) -> None:
        self.trace_id = uuid4().hex
        self.conversation_id = conversation_id
        self.prompt_version = prompt_version
        self.model = model
        self.mode = mode
        self.max_tool_output_chars = max(500, max_tool_output_chars)
        self.timestamp = datetime.now(UTC).isoformat()
        self._turn_start = time.monotonic()
        self.spans: list[SpanRecord] = []
        self.tool_call_details: list[ToolCallTrace] = []
        self.tool_rounds = 0
        self.tools_used: list[str] = []
        self.tool_errors = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.cached_tokens = 0
        self.products_returned = 0
        self.shops_returned = 0
        self.status: Literal["ok", "error"] = "ok"
        self.error_type: str | None = None

    def offset_ms(self) -> float:
        return (time.monotonic() - self._turn_start) * 1000

    def record_span(
        self,
        *,
        name: str,
        kind: SpanKind,
        started_offset_ms: float,
        duration_ms: float,
        status: Literal["ok", "error"] = "ok",
        attributes: dict[str, Any] | None = None,
    ) -> SpanRecord:
        span = SpanRecord(
            span_id=uuid4().hex[:12],
            name=name,
            kind=kind,
            started_offset_ms=started_offset_ms,
            duration_ms=duration_ms,
            status=status,
            attributes=attributes or {},
        )
        self.spans.append(span)
        return span

    def add_usage(self, *, input_tokens: int, output_tokens: int, cached_tokens: int) -> None:
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        self.cached_tokens += cached_tokens

    def record_tool_payload(
        self,
        *,
        name: str,
        raw_arguments: Any,
        output: str,
        status: Literal["ok", "error"] = "ok",
        duration_ms: float = 0.0,
        error_code: str | None = None,
    ) -> ToolCallTrace:
        captured = str(output)
        limit = self.max_tool_output_chars
        if len(captured) > limit:
            try:
                captured = json.dumps(json.loads(captured), ensure_ascii=False, separators=(",", ":"))
            except json.JSONDecodeError:
                pass  # Non-JSON tool text keeps the existing bounded excerpt.
        complete = len(captured) <= limit
        if not complete:
            try:
                json.loads(captured)
                captured = '{"evidence_incomplete":true}'
            except json.JSONDecodeError:
                captured = _truncate_text(captured, limit)
        record = ToolCallTrace(
            name=name,
            arguments=_sanitize_tool_arguments(raw_arguments),
            output=captured,
            output_complete=complete,
            status=status,
            duration_ms=duration_ms,
            error_code=error_code,
        )
        self.tool_call_details.append(record)
        return record

    def summary_dict(self) -> dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "timestamp": self.timestamp,
            "conversation_id": self.conversation_id,
            "mode": self.mode,
            "prompt_version": self.prompt_version,
            "model": self.model,
            "status": self.status,
            "error_type": self.error_type,
            "tool_rounds": self.tool_rounds,
            "tools_used": self.tools_used,
            "tool_errors": self.tool_errors,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cached_tokens": self.cached_tokens,
            "products_returned": self.products_returned,
            "shops_returned": self.shops_returned,
            "duration_ms": round(self.offset_ms()),
        }

    def to_dict(self, *, include_tool_payloads: bool = False) -> dict[str, Any]:
        payload: dict[str, Any] = {
            **self.summary_dict(),
            "spans": [span.to_dict() for span in self.spans],
        }
        if include_tool_payloads:
            payload["tool_call_details"] = [item.to_dict() for item in self.tool_call_details]
        return payload


class TraceExporter(Protocol):
    def export(self, trace: TurnTrace) -> None: ...


class LoggingTraceExporter:
    """Emit structured turn trace logs compatible with JSON log collectors."""

    def export(self, trace: TurnTrace) -> None:
        logger.info(
            "chat_turn_completed %s",
            json.dumps(trace.to_dict(), ensure_ascii=False),
        )


class JsonlTraceExporter:
    """Append full turn traces to a JSONL file for offline evaluation and dashboards."""

    def __init__(self, path: Path, *, include_tool_payloads: bool = False) -> None:
        self.path = path
        self.include_tool_payloads = include_tool_payloads
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def export(self, trace: TurnTrace) -> None:
        line = json.dumps(
            trace.to_dict(include_tool_payloads=self.include_tool_payloads),
            ensure_ascii=False,
        )
        with self._lock, self.path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")


class CompositeTraceExporter:
    """Fan out traces to multiple exporters without failing the chat turn on export errors."""

    def __init__(self, exporters: list[TraceExporter]) -> None:
        self._exporters = exporters

    def export(self, trace: TurnTrace) -> None:
        for exporter in self._exporters:
            try:
                exporter.export(trace)
            except (OSError, ValueError, TypeError, RuntimeError) as exc:  # pragma: no cover - defensive guard
                logger.warning("Trace exporter %s failed: %s", type(exporter).__name__, exc)
