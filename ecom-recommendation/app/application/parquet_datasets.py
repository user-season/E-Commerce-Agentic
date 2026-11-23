"""Parquet batch validation and row decoding for staged datasets."""

import json
from io import BytesIO
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
from pydantic import ValidationError

from app.application.dataset_schemas import CatalogRow, PurchaseRow

PARQUET_CONTENT_TYPE = "application/vnd.apache.parquet"
MAX_PARQUET_BATCH_BYTES = 64 * 1024 * 1024
MAX_PARQUET_BATCH_ROWS = 100_000

PURCHASE_SCHEMA = pa.schema([
    ("order_id", pa.string()),
    ("user_id", pa.string()),
    ("product_id", pa.string()),
    ("purchased_at", pa.string()),
    ("quantity", pa.int64()),
])
CATALOG_SCHEMA = pa.schema([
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


class InvalidParquetBatch(ValueError):
    """A Parquet batch does not match the accepted dataset schema."""


def decode_parquet_batch(kind: str, payload: bytes) -> list[dict[str, Any]]:
    schema = {"purchases": PURCHASE_SCHEMA, "catalog": CATALOG_SCHEMA}.get(kind)
    if schema is None:
        raise InvalidParquetBatch("Unsupported dataset batch type")
    if not payload or len(payload) > MAX_PARQUET_BATCH_BYTES:
        raise InvalidParquetBatch("Parquet batch size is outside the accepted range")
    try:
        parquet_file = pq.ParquetFile(BytesIO(payload))
        actual_schema = parquet_file.schema_arrow
        if actual_schema.names != schema.names or any(
            actual.type != expected.type
            for actual, expected in zip(actual_schema, schema, strict=True)
        ):
            raise InvalidParquetBatch("Parquet batch schema does not match the dataset contract")
        if parquet_file.metadata.num_rows > MAX_PARQUET_BATCH_ROWS:
            raise InvalidParquetBatch("Parquet batch contains too many rows")
        table = parquet_file.read()
        table.validate(full=True)
        rows = table.to_pylist()
        model = PurchaseRow if kind == "purchases" else CatalogRow
        validated = []
        for row in rows:
            if kind == "catalog":
                row["attributes"] = json.loads(row.pop("attributes_json"))
                if not isinstance(row["attributes"], dict):
                    raise InvalidParquetBatch("Catalog attributes_json must contain a JSON object")
            validated.append(model.model_validate(row).model_dump(mode="json"))
        return validated
    except InvalidParquetBatch:
        raise
    except (pa.ArrowException, OSError, ValueError, TypeError, KeyError, ValidationError) as exc:
        raise InvalidParquetBatch("Parquet batch is malformed or contains invalid rows") from exc
