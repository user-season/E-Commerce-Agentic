"""Unit tests for bounded Recommendation Parquet encoding."""

from io import BytesIO

import pyarrow.parquet as pq
import pytest

from app.modules.recommendation import parquet_export


def purchase_row(index: int) -> dict[str, object]:
    return {
        "order_id": f"order-{index}",
        "user_id": f"user-{index}",
        "product_id": f"product-{index}",
        "purchased_at": "2026-11-12T12:00:00Z",
        "quantity": 1,
    }


def catalog_row(index: int) -> dict[str, object]:
    return {
        "product_id": f"product-{index}",
        "name": "Product",
        "description": None,
        "category_id": "category-1",
        "category_path": ["Root", "Category"],
        "brand_id": None,
        "brand_name": None,
        "attributes": {"color": "blue", "size": ["S", "M"]},
        "product_status": "approved",
        "shop_status": "active",
        "variant_status": True,
        "available_stock": 5,
    }


def test_encodes_purchase_rows_with_recommendation_schema():
    payloads = list(parquet_export.iter_parquet_batches("purchases", [purchase_row(1)]))

    assert len(payloads) == 1
    table = pq.read_table(BytesIO(payloads[0]))
    assert table.column_names == ["order_id", "user_id", "product_id", "purchased_at", "quantity"]
    assert table.to_pylist() == [purchase_row(1)]


def test_serializes_catalog_attributes_as_canonical_json():
    payload = next(parquet_export.iter_parquet_batches("catalog", [catalog_row(1)]))
    row = pq.read_table(BytesIO(payload)).to_pylist()[0]

    assert row["attributes_json"] == '{"color":"blue","size":["S","M"]}'
    assert "attributes" not in row


def test_splits_encoded_pages_over_byte_limit(monkeypatch):
    single_row_size = len(next(parquet_export.iter_parquet_batches("purchases", [purchase_row(1)])))
    monkeypatch.setattr(parquet_export, "MAX_PARQUET_BATCH_BYTES", single_row_size)

    payloads = list(parquet_export.iter_parquet_batches("purchases", [purchase_row(1), purchase_row(2)]))

    assert len(payloads) == 2
    assert all(len(payload) <= single_row_size for payload in payloads)
    assert all(pq.read_table(BytesIO(payload)).num_rows == 1 for payload in payloads)


def test_rejects_single_row_over_byte_limit(monkeypatch):
    monkeypatch.setattr(parquet_export, "MAX_PARQUET_BATCH_BYTES", 1)

    with pytest.raises(parquet_export.ParquetBatchTooLarge):
        list(parquet_export.iter_parquet_batches("purchases", [purchase_row(1)]))


def test_rejects_oversized_page_row_count(monkeypatch):
    monkeypatch.setattr(parquet_export, "MAX_PARQUET_BATCH_ROWS", 1)

    with pytest.raises(ValueError, match="page exceeds the batch row limit"):
        list(parquet_export.iter_parquet_batches("purchases", [purchase_row(1), purchase_row(2)]))


def test_rejects_unknown_batch_type():
    with pytest.raises(ValueError, match="Unsupported"):
        list(parquet_export.iter_parquet_batches("unknown", []))
