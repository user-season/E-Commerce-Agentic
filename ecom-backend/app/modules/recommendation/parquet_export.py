"""Encode bounded recommendation dataset pages as the accepted Parquet contract."""

import json
from collections.abc import Iterator
from io import BytesIO
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

MAX_PARQUET_BATCH_BYTES = 64 * 1024 * 1024
MAX_PARQUET_BATCH_ROWS = 100_000

_PURCHASE_SCHEMA = pa.schema([
    ("order_id", pa.string()),
    ("user_id", pa.string()),
    ("product_id", pa.string()),
    ("purchased_at", pa.string()),
    ("quantity", pa.int64()),
])
_CATALOG_SCHEMA = pa.schema([
    ("product_id", pa.string()),
    ("name", pa.string()),
    ("description", pa.string()),
    ("category_id", pa.string()),
    ("category_path", pa.list_(pa.string())),
    ("brand_id", pa.string()),
    ("brand_name", pa.string()),
    ("attributes_json", pa.string()),
    ("product_status", pa.string()),
    ("shop_status", pa.string()),
    ("variant_status", pa.bool_()),
    ("available_stock", pa.int64()),
])
_SCHEMAS = {"purchases": _PURCHASE_SCHEMA, "catalog": _CATALOG_SCHEMA}


class ParquetBatchTooLarge(ValueError):
    """A single dataset row cannot fit the accepted Parquet batch limit."""


def iter_parquet_batches(kind: str, rows: list[dict[str, Any]]) -> Iterator[bytes]:
    schema = _SCHEMAS.get(kind)
    if schema is None:
        raise ValueError("Unsupported recommendation dataset batch type")
    if len(rows) > MAX_PARQUET_BATCH_ROWS:
        raise ValueError("Recommendation dataset page exceeds the batch row limit")
    if not rows:
        return

    normalized = rows
    if kind == "catalog":
        normalized = [
            {
                **row,
                "attributes_json": json.dumps(
                    row.get("attributes", {}), ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                ),
            }
            for row in rows
        ]

    def encode(batch_rows: list[dict[str, Any]]) -> bytes:
        table = pa.Table.from_pylist(batch_rows, schema=schema)
        output = BytesIO()
        pq.write_table(table, output, compression="zstd")
        return output.getvalue()

    def split(batch_rows: list[dict[str, Any]]) -> Iterator[bytes]:
        payload = encode(batch_rows)
        if len(payload) <= MAX_PARQUET_BATCH_BYTES:
            yield payload
            return
        if len(batch_rows) == 1:
            raise ParquetBatchTooLarge("A recommendation dataset row exceeds the Parquet batch byte limit")
        midpoint = len(batch_rows) // 2
        yield from split(batch_rows[:midpoint])
        yield from split(batch_rows[midpoint:])

    yield from split(normalized)
