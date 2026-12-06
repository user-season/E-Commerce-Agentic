import json
from uuid import UUID, uuid4

import pytest

from app.application.response_builder import (
    FINAL_RESPONSE_FORMAT,
    build_comparison,
    parse_final_answer,
)
from app.domain.catalog import ProductCard

PRODUCT_ID = UUID("00000000-0000-0000-0000-000000000001")
SECOND_PRODUCT_ID = UUID("00000000-0000-0000-0000-000000000002")


def _product(product_id: UUID, *, variant: dict | None = None) -> ProductCard:
    return ProductCard(
        id=product_id,
        name=f"Product {product_id}",
        slug=f"product-{product_id}",
        category_id=uuid4(),
        min_price=100,
        average_rating=4.5,
        review_count=3,
        sold_count=8,
        thumbnail_url=None,
        selected_variant=variant or {},
    )


def test_final_response_format_keeps_strict_schema_contract():
    schema = FINAL_RESPONSE_FORMAT["format"]

    assert schema["type"] == "json_schema"
    assert schema["name"] == "chat_answer"
    assert schema["strict"] is True
    assert schema["schema"]["required"] == [
        "answer", "product_ids", "shop_ids", "compare_product_ids", "clarification", "is_off_topic",
    ]
    assert schema["schema"]["additionalProperties"] is False


def test_parse_final_answer_preserves_defaults_and_cleans_values():
    raw_text = json.dumps({
        "answer": "  Kết quả phù hợp.  ",
        "product_ids": [str(PRODUCT_ID)],
        "clarification": "  Bạn ưu tiên giá hay pin?  ",
    })

    assert parse_final_answer(raw_text) == (
        "Kết quả phù hợp.", [PRODUCT_ID], [], [], "Bạn ưu tiên giá hay pin?",
    )


def test_parse_final_answer_truncates_long_clarification():
    raw_text = json.dumps({
        "answer": "Kết quả.",
        "product_ids": [],
        "clarification": "x" * 301,
    })

    assert parse_final_answer(raw_text)[-1] == "x" * 300


@pytest.mark.parametrize("payload", [
    {"product_ids": []},
    {"answer": "Kết quả.", "product_ids": [], "unexpected": True},
    {"answer": "Kết quả.", "product_ids": "not-a-list"},
    {"answer": "Kết quả.", "product_ids": ["not-a-uuid"]},
    {"answer": "Kết quả.", "product_ids": [], "clarification": 5},
])
def test_parse_final_answer_rejects_invalid_payloads(payload):
    with pytest.raises((TypeError, ValueError)):
        parse_final_answer(json.dumps(payload))


def test_parse_final_answer_rejects_invalid_json():
    with pytest.raises(json.JSONDecodeError):
        parse_final_answer("not-json")


def test_build_comparison_keeps_order_deduplicates_and_uses_variant_details():
    first = _product(PRODUCT_ID, variant={
        "price": "125", "sku": "SKU-1", "available_quantity": 4,
        "attributes": {"color": "black"},
    })
    second = _product(SECOND_PRODUCT_ID)

    rows = build_comparison(
        {PRODUCT_ID: first, SECOND_PRODUCT_ID: second},
        [PRODUCT_ID, PRODUCT_ID, SECOND_PRODUCT_ID, uuid4()],
    )

    assert [row["id"] for row in rows] == [str(PRODUCT_ID), str(SECOND_PRODUCT_ID)]
    assert rows[0]["price"] == "125"
    assert rows[0]["sku"] == "SKU-1"
    assert rows[0]["available_quantity"] == 4
    assert rows[0]["attributes"] == {"color": "black"}
    assert rows[1]["price"] == "100"


def test_build_comparison_returns_empty_when_fewer_than_two_products_match():
    product = _product(PRODUCT_ID)

    assert build_comparison({PRODUCT_ID: product}, [PRODUCT_ID, uuid4()]) == []
