"""Structured response schema and conversion helpers for chat turns."""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from app.domain.catalog import ProductCard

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
            },
            "required": [
                "answer", "product_ids", "shop_ids", "compare_product_ids", "clarification",
            ],
            "additionalProperties": False,
        },
    },
}

_ALLOWED_ANSWER_KEYS = frozenset({
    "answer", "product_ids", "shop_ids", "compare_product_ids", "clarification",
})


def _parse_uuid_list(raw: Any) -> list[UUID]:
    if not isinstance(raw, list) or any(not isinstance(item, str) for item in raw):
        raise ValueError("Expected list of UUID strings")
    return [UUID(item) for item in raw]


def parse_final_answer(raw_text: str) -> tuple[str, list[UUID], list[UUID], list[UUID], str | None]:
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
    cleaned_clarification = clarification.strip()[:300] if clarification and clarification.strip() else None
    return (
        payload["answer"].strip(),
        _parse_uuid_list(payload["product_ids"]),
        _parse_uuid_list(payload.get("shop_ids", [])),
        _parse_uuid_list(payload.get("compare_product_ids", [])),
        cleaned_clarification,
    )


def build_comparison(products: dict[UUID, ProductCard], compare_ids: list[UUID]) -> list[dict[str, Any]]:
    selected = [products[pid] for pid in dict.fromkeys(compare_ids) if pid in products]
    if len(selected) < 2:
        return []
    rows = []
    for product in selected:
        variant = product.selected_variant or {}
        row: dict[str, Any] = {
            "id": str(product.id),
            "name": product.name,
            "price": str(variant.get("price", product.min_price)),
            "average_rating": product.average_rating,
            "review_count": product.review_count,
            "sold_count": product.sold_count,
        }
        if variant.get("sku"):
            row["sku"] = variant["sku"]
        if "available_quantity" in variant:
            row["available_quantity"] = variant["available_quantity"]
        if variant.get("attributes"):
            row["attributes"] = variant["attributes"]
        rows.append(row)
    return rows
