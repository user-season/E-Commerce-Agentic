"""Batch-Parquet dataset staging and manifest API integration tests."""

from io import BytesIO

import pyarrow as pa
import pyarrow.parquet as pq
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
API_KEY = "x" * 32
AUTH = {"X-API-Key": API_KEY}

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


def parquet_bytes(schema, rows):
    output = BytesIO()
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), output)
    return output.getvalue()


def snapshot_metadata():
    return {
        "source": "commerce_backend_export",
        "snapshot_at": "2026-11-22T00:00:00Z",
        "source_range": {
            "start": "2026-11-01T00:00:00Z",
            "end": "2026-11-22T00:00:00Z",
        },
        "purchase_row_count": 2,
        "catalog_row_count": 2,
    }


def test_parquet_batches_publish_manifest_and_remain_trainable(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))
    purchases = [
        {
            "order_id": "10000000-0000-0000-0000-000000000001",
            "user_id": "40000000-0000-0000-0000-000000000001",
            "product_id": f"20000000-0000-0000-0000-00000000000{index}",
            "purchased_at": f"2026-11-{index + 10:02d}T12:00:00Z",
            "quantity": 1,
        }
        for index in (1, 2)
    ]
    catalog = [
        {
            "product_id": f"20000000-0000-0000-0000-00000000000{index}",
            "name": f"Product {index}",
            "description": None,
            "category_id": None,
            "category_path": [],
            "brand_id": None,
            "brand_name": None,
            "attributes_json": "{}",
            "product_status": "APPROVED",
            "shop_status": "ACTIVE",
            "variant_status": True,
            "available_stock": 4,
        }
        for index in (1, 2)
    ]

    staged = client.post("/api/v1/datasets/staging", headers=AUTH, json=snapshot_metadata())
    assert staged.status_code == 201
    dataset_id = staged.json()["dataset_id"]
    assert staged.json()["status"] == "uploading"

    for kind, schema, rows in (
        ("purchases", PURCHASE_SCHEMA, purchases),
        ("catalog", CATALOG_SCHEMA, catalog),
    ):
        for batch_index, row in enumerate(rows):
            uploaded = client.put(
                f"/api/v1/datasets/{dataset_id}/batches/{kind}/{batch_index}",
                headers={**AUTH, "Content-Type": "application/vnd.apache.parquet"},
                content=parquet_bytes(schema, [row]),
            )
            assert uploaded.status_code == 200
            assert uploaded.json()["row_count"] == 1

    finalized = client.post(f"/api/v1/datasets/{dataset_id}/finalize", headers=AUTH)
    assert finalized.status_code == 200
    result = finalized.json()
    assert result["status"] == "ready"
    assert result["manifest"]["format"] == "parquet_batches"
    assert result["manifest"]["purchase_row_count"] == 2
    assert result["manifest"]["catalog_row_count"] == 2
    assert len(result["manifest"]["batches"]) == 4
    assert all(batch["sha256"] and batch["byte_size"] > 0 for batch in result["manifest"]["batches"])

    fetched = client.get(f"/api/v1/datasets/{dataset_id}", headers=AUTH)
    assert fetched.status_code == 200
    assert len(fetched.json()["purchase_rows"]) == 2
    assert len(fetched.json()["catalog_rows"]) == 2

    deleted = client.delete(f"/api/v1/datasets/{dataset_id}", headers=AUTH)
    assert deleted.status_code == 204
    assert not (tmp_path / "datasets" / f"{dataset_id}.json").exists()
    assert not (tmp_path / "datasets" / dataset_id).exists()
    assert client.get(f"/api/v1/datasets/{dataset_id}", headers=AUTH).status_code == 404


def test_parquet_dataset_cannot_finalize_when_batch_is_missing(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))

    staged = client.post("/api/v1/datasets/staging", headers=AUTH, json=snapshot_metadata())
    dataset_id = staged.json()["dataset_id"]

    finalized = client.post(f"/api/v1/datasets/{dataset_id}/finalize", headers=AUTH)

    assert finalized.status_code == 409
    assert finalized.json()["detail"]["code"] == "dataset_batches_incomplete"


def test_parquet_upload_rejects_purchase_without_catalog_mapping(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_DIR", str(tmp_path))
    metadata = {**snapshot_metadata(), "purchase_row_count": 1, "catalog_row_count": 1}
    staged = client.post("/api/v1/datasets/staging", headers=AUTH, json=metadata)
    dataset_id = staged.json()["dataset_id"]
    purchase = {
        "order_id": "10000000-0000-0000-0000-000000000001",
        "user_id": "40000000-0000-0000-0000-000000000001",
        "product_id": "20000000-0000-0000-0000-000000000099",
        "purchased_at": "2026-11-12T12:00:00Z",
        "quantity": 1,
    }
    catalog = {
        "product_id": "20000000-0000-0000-0000-000000000001",
        "name": "Product one",
        "description": None,
        "category_id": None,
        "category_path": [],
        "brand_id": None,
        "brand_name": None,
        "attributes_json": "{}",
        "product_status": "APPROVED",
        "shop_status": "ACTIVE",
        "variant_status": True,
        "available_stock": 1,
    }
    for kind, schema, row in (
        ("purchases", PURCHASE_SCHEMA, purchase),
        ("catalog", CATALOG_SCHEMA, catalog),
    ):
        response = client.put(
            f"/api/v1/datasets/{dataset_id}/batches/{kind}/0",
            headers={**AUTH, "Content-Type": "application/vnd.apache.parquet"},
            content=parquet_bytes(schema, [row]),
        )
        assert response.status_code == 200

    finalized = client.post(f"/api/v1/datasets/{dataset_id}/finalize", headers=AUTH)

    assert finalized.status_code == 422
    assert finalized.json()["detail"]["code"] == "dataset_product_mapping_invalid"
