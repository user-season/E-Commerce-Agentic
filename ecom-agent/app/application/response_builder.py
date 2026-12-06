"""Structured response schema and conversion helpers for chat turns."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from app.application.hydration import build_comparison

__all__ = [
    "FINAL_RESPONSE_FORMAT",
    "ParsedFinalAnswer",
    "build_comparison",
    "parse_final_answer",
    "parse_final_answer_structured",
]

FINAL_RESPONSE_FORMAT = {
    "format": {
        "type": "json_schema",
        "name": "chat_answer",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "answer": {"type": "string"},
                "product_ids": {"type": "array", "items": {"type": "string"}},
                "shop_ids": {"type": "array", "items": {"type": "string"}},
                "compare_product_ids": {"type": "array", "items": {"type": "string"}},
                "clarification": {"type": ["string", "null"]},
                "is_off_topic": {"type": "boolean"},
            },
            "required": [
                "answer",
                "product_ids",
                "shop_ids",
                "compare_product_ids",
                "clarification",
                "is_off_topic",
            ],
            "additionalProperties": False,
        },
    },
}

_ALLOWED_ANSWER_KEYS = frozenset({
    "answer",
    "product_ids",
    "shop_ids",
    "compare_product_ids",
    "clarification",
    "is_off_topic",
})


@dataclass(frozen=True)
class ParsedFinalAnswer:
    answer: str
    product_ids: list[UUID]
    shop_ids: list[UUID]
    compare_ids: list[UUID]
    clarification: str | None
    is_off_topic: bool = False


def _parse_uuid_list(raw: Any) -> list[UUID]:
    if not isinstance(raw, list) or any(not isinstance(item, str) for item in raw):
        raise ValueError("Expected list of UUID strings")
    return [UUID(item) for item in raw]


def parse_final_answer_structured(raw_text: str) -> ParsedFinalAnswer:
    payload = json.loads(raw_text)
    if (
        not isinstance(payload, dict)
        or not {"answer", "product_ids"}.issubset(payload)
        or not set(payload).issubset(_ALLOWED_ANSWER_KEYS)
        or not isinstance(payload["answer"], str)
    ):
        raise ValueError("Invalid final answer shape")
    clarification = payload.get("clarification")
    if clarification is not None and not isinstance(clarification, str):
        raise ValueError("Invalid clarification value")
    is_off_topic = payload.get("is_off_topic", False)
    if not isinstance(is_off_topic, bool):
        raise ValueError("Invalid is_off_topic value")
    cleaned_clarification = (
        clarification.strip()[:300] if clarification and clarification.strip() else None
    )
    return ParsedFinalAnswer(
        answer=payload["answer"].strip(),
        product_ids=_parse_uuid_list(payload["product_ids"]),
        shop_ids=_parse_uuid_list(payload.get("shop_ids", [])),
        compare_ids=_parse_uuid_list(payload.get("compare_product_ids", [])),
        clarification=cleaned_clarification,
        is_off_topic=is_off_topic,
    )


def parse_final_answer(raw_text: str) -> tuple[str, list[UUID], list[UUID], list[UUID], str | None]:
    parsed = parse_final_answer_structured(raw_text)
    return (
        parsed.answer,
        parsed.product_ids,
        parsed.shop_ids,
        parsed.compare_ids,
        parsed.clarification,
    )
