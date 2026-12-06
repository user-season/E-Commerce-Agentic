"""Backend-to-Recommendation client, export, and remote job lifecycle tests."""

import json
from datetime import UTC, datetime, timedelta
from io import BytesIO
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pyarrow.parquet as pq
import pytest
from pydantic import SecretStr

from app.core.config import get_settings
from app.modules.catalog.models import Brand, Category, Product, ProductVariant
from app.modules.inventory.models import Inventory
from app.modules.orders.models import Order, OrderItem, ShopOrder
from app.modules.recommendation import client as recommendation_client_module
from app.modules.recommendation.client import RecommendationClient, RecommendationServiceError
from app.modules.recommendation.models import DatasetExtractionJob, TrainingJob
from app.modules.recommendation.service import (
    extract_dataset,
    refresh_training_job,
    run_extraction_job,
    run_training_job,
)
from app.modules.sellers.seller_models import Shop
from app.modules.users.user_models import User


def make_catalog_order(db, *, status="DELIVERED", days_ago=1, description="Product description"):
    owner = User(
        email=f"owner-{uuid4()}@example.test", password_hash="unused", full_name="Owner", status="active",
    )
    buyer = User(
        email=f"buyer-{uuid4()}@example.test", password_hash="unused", full_name="Buyer", status="active",
    )
    db.add_all([owner, buyer])
    db.flush()
    shop = Shop(owner_id=owner.id, name="Active Shop", slug=f"shop-{uuid4().hex}", status="active")
    category = Category(name="Category", slug=f"category-{uuid4().hex}", is_active=True)
    brand = Brand(name="Brand", slug=f"brand-{uuid4().hex}")
    db.add_all([shop, category, brand])
    db.flush()
    product = Product(
        shop_id=shop.id, category_id=category.id, brand_id=brand.id, name="Test product",
        slug=f"product-{uuid4().hex}", description=description, status="approved",
    )
    db.add(product)
    db.flush()
    variant = ProductVariant(product_id=product.id, sku=f"SKU-{uuid4().hex}", price=5, attributes={"color": "blue"})
    db.add(variant)
    db.flush()
    db.add(Inventory(variant_id=variant.id, quantity_on_hand=12, quantity_reserved=2))
    created_at = datetime.now(UTC) - timedelta(days=days_ago)
    order = Order(
        order_number=f"ORDER-{uuid4().hex}", user_id=buyer.id, status="COMPLETED", total_amount=5,
        shipping_address_snapshot={"private": "must-not-export"}, created_at=created_at, updated_at=created_at,
    )
    db.add(order)
    db.flush()
    part = ShopOrder(order_id=order.id, shop_id=shop.id, status=status, subtotal_amount=5)
    db.add(part)
    db.flush()
    db.add(OrderItem(
        shop_order_id=part.id, product_id=product.id, variant_id=variant.id,
        product_name=product.name, sku_snapshot=variant.sku, attributes_snapshot=variant.attributes,
        unit_price=5, quantity=2, total_amount=10,
    ))
    db.flush()
    return {"order": order, "shop": shop, "product": product, "variant": variant, "buyer": buyer}


def install_recommendation_transport(monkeypatch, handler):
    original_client = httpx.Client
    settings = get_settings()
    monkeypatch.setattr(settings, "RECOMMENDATION_BASE_URL", "http://recommendation.test")
    monkeypatch.setattr(settings, "RECOMMENDATION_API_KEY", SecretStr("m" * 32))
    def mocked_client(**kwargs):
        kwargs.pop("transport", None)
        return original_client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(recommendation_client_module.httpx, "Client", mocked_client)


def use_request_db_for_background(monkeypatch, db):
    class SessionContext:
        def __enter__(self):
            return db

        def __exit__(self, *args):
            return False

    monkeypatch.setattr("app.modules.recommendation.service.SessionLocal", SessionContext)



def test_recommendation_client_preserves_legacy_json_contract_and_auth(monkeypatch):
    observed = []
    dataset_id = str(uuid4())

    def handler(request):
        observed.append(request)
        return httpx.Response(201, json={"dataset_id": dataset_id, "status": "ready"})

    install_recommendation_transport(monkeypatch, handler)
    dataset = RecommendationClient().create_dataset({"source": "backend_export"})

    assert dataset["dataset_id"] == dataset_id
    assert dataset["status"] == "ready"
    assert observed[0].url.path == "/api/v1/datasets"
    assert observed[0].read() == b'{"source":"backend_export"}'
    assert observed[0].headers["X-API-Key"] == "m" * 32


def test_recommendation_client_stages_uploads_and_finalizes_parquet_batches(monkeypatch):
    observed = []
    dataset_id = str(uuid4())

    def handler(request):
        observed.append(request)
        if request.url.path == "/api/v1/datasets/staging":
            return httpx.Response(201, json={"dataset_id": dataset_id, "status": "uploading"})
        if request.method == "PUT":
            return httpx.Response(200, json={
                "dataset_id": dataset_id,
                "batch_index": int(request.url.path.rsplit("/", 1)[-1]),
                "row_count": 1,
            })
        return httpx.Response(200, json={"dataset_id": dataset_id, "status": "ready"})

    install_recommendation_transport(monkeypatch, handler)
    gateway = RecommendationClient()
    metadata = {
        "source": "commerce_backend_export",
        "snapshot_at": "2026-01-02T00:00:00Z",
        "source_range": {"start": "2026-01-01T00:00:00Z", "end": "2026-01-02T00:00:00Z"},
        "purchase_row_count": 1,
        "catalog_row_count": 1,
    }

    staged = gateway.stage_dataset(metadata)
    gateway.upload_dataset_batch(staged["dataset_id"], "purchases", 0, b"purchase-parquet")
    gateway.upload_dataset_batch(staged["dataset_id"], "catalog", 0, b"catalog-parquet")
    finalized = gateway.finalize_dataset(staged["dataset_id"])

    assert finalized["status"] == "ready"
    assert [request.method for request in observed] == ["POST", "PUT", "PUT", "POST"]
    assert [request.url.path for request in observed] == [
        "/api/v1/datasets/staging",
        f"/api/v1/datasets/{dataset_id}/batches/purchases/0",
        f"/api/v1/datasets/{dataset_id}/batches/catalog/0",
        f"/api/v1/datasets/{dataset_id}/finalize",
    ]
    assert observed[0].read() == httpx.Request("POST", "http://test", json=metadata).read()
    assert observed[1].headers["content-type"] == "application/vnd.apache.parquet"
    assert observed[1].read() == b"purchase-parquet"
    assert observed[2].read() == b"catalog-parquet"
    assert all(request.headers["X-API-Key"] == "m" * 32 for request in observed)


def test_recommendation_client_rejects_invalid_staging_response(monkeypatch):
    install_recommendation_transport(monkeypatch, lambda request: httpx.Response(
        201, json={"dataset_id": "not-a-uuid", "status": "uploading"},
    ))

    with pytest.raises(RecommendationServiceError, match="dataset ID"):
        RecommendationClient().stage_dataset({})


def test_recommendation_client_keeps_training_lifecycle_contract(monkeypatch):
    observed = []
    dataset_id = str(uuid4())

    def handler(request):
        observed.append(request)
        if request.url.path == "/api/v1/training-jobs":
            return httpx.Response(202, json={"job_id": str(uuid4()), "status": "queued"})
        return httpx.Response(200, json={"job_id": request.url.path.rsplit("/", 1)[-1], "status": "succeeded"})

    install_recommendation_transport(monkeypatch, handler)
    gateway = RecommendationClient()
    submitted = gateway.create_training_job(dataset_id)
    fetched = gateway.get_training_job(submitted["job_id"])

    assert submitted["status"] == "queued"
    assert fetched["status"] == "succeeded"
    assert observed[0].headers["X-API-Key"] == "m" * 32
    assert observed[1].headers["X-API-Key"] == "m" * 32
    assert observed[0].read() == f'{{"dataset_id":"{dataset_id}"}}'.encode()
    assert observed[1].url.path == f"/api/v1/training-jobs/{submitted['job_id']}"


def test_recommendation_client_translates_timeout_without_retry(monkeypatch):
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("slow response", request=request)

    install_recommendation_transport(monkeypatch, handler)

    with pytest.raises(RecommendationServiceError, match="unavailable"):
        RecommendationClient().create_training_job(str(uuid4()))
    assert calls == 1


def test_dataset_export_contains_delivered_rows_only_and_no_customer_identity(db):
    delivered = make_catalog_order(db, status="DELIVERED")
    make_catalog_order(db, status="SHIPPED")
    make_catalog_order(db, status="CANCELLED")

    document = extract_dataset(db, lookback_days=30)

    assert len(document["purchase_rows"]) == 1
    purchase = document["purchase_rows"][0]
    assert purchase["order_id"] == str(delivered["order"].id)
    assert purchase["user_id"] == str(delivered["buyer"].id)
    assert purchase["product_id"] == str(delivered["product"].id)
    assert purchase["quantity"] == 2
    assert "email" not in str(document).lower()
    catalog = next(
        row for row in document["catalog_rows"]
        if row["product_id"] == str(delivered["product"].id)
    )
    assert catalog["product_id"] == str(delivered["product"].id)
    assert catalog["available_stock"] == 10
    assert catalog["product_status"] == "approved"
    assert catalog["shop_status"] == "active"
    assert catalog["variant_status"] is True
    assert "attributes_snapshot" not in catalog
    assert document["snapshot_at"].endswith("Z")
    assert document["source_range"]["start"].endswith("Z")


def test_extraction_job_stages_parquet_batches_and_finalizes_before_success(db, monkeypatch):
    use_request_db_for_background(monkeypatch, db)
    order = make_catalog_order(db)
    remote_id = str(uuid4())
    observed = []

    def handler(request):
        observed.append(request)
        if request.url.path == "/api/v1/datasets/staging":
            return httpx.Response(201, json={"dataset_id": remote_id, "status": "uploading"})
        if request.url.path.endswith("/finalize"):
            return httpx.Response(200, json={
                "dataset_id": remote_id,
                "status": "ready",
                "metadata": {"purchase_row_count": 1, "catalog_product_count": 1},
            })
        if request.method == "PUT":
            return httpx.Response(200, json={
                "dataset_id": remote_id,
                "batch_index": int(request.url.path.rsplit("/", 1)[-1]),
                "row_count": 1,
            })
        return httpx.Response(404)

    install_recommendation_transport(monkeypatch, handler)
    job = DatasetExtractionJob(
        requested_by=uuid4(), dataset_id="pending", lookback_days=30,
        status="queued", stage="queued", events=[],
    )
    db.add(job)
    db.commit()

    run_extraction_job(job.id)
    db.refresh(job)

    assert job.status == "succeeded", job.error
    assert job.dataset_id == remote_id
    assert job.result["metadata"]["purchase_row_count"] == 1
    assert job.finished_at is not None
    assert [request.method for request in observed] == ["POST", "PUT", "PUT", "POST"]
    assert [request.url.path.rsplit("/", 2)[-2:] for request in observed[1:3]] == [
        ["purchases", "0"], ["catalog", "0"],
    ]
    assert observed[0].url.path == "/api/v1/datasets/staging"
    staging_metadata = json.loads(observed[0].read())
    assert staging_metadata["source"] == "commerce_backend_export"
    assert staging_metadata["purchase_row_count"] == 1
    assert staging_metadata["catalog_row_count"] == 1
    assert staging_metadata["snapshot_at"].endswith("Z")
    assert staging_metadata["source_range"]["start"].endswith("Z")
    assert staging_metadata["source_range"]["end"].endswith("Z")
    purchase_table = pq.read_table(BytesIO(observed[1].read()))
    catalog_table = pq.read_table(BytesIO(observed[2].read()))
    assert purchase_table.num_rows == 1
    assert purchase_table.column_names == ["order_id", "user_id", "product_id", "purchased_at", "quantity"]
    assert purchase_table.to_pylist()[0]["product_id"] == str(order["product"].id)
    assert catalog_table.num_rows == 1
    assert catalog_table.to_pylist()[0]["product_id"] == str(order["product"].id)
    assert "attributes_json" in catalog_table.column_names


def test_extraction_paginates_purchase_rows_using_line_id_cursor(db, monkeypatch):
    from app.modules.recommendation import service as recommendation_service

    page_size = 2
    monkeypatch.setattr(
        recommendation_service, "get_settings", lambda: SimpleNamespace(
            RECOMMENDATION_EXPORT_PAGE_SIZE=page_size,
            RECOMMENDATION_MAX_PURCHASE_ROWS=100_000,
            RECOMMENDATION_MAX_CATALOG_ROWS=50_000,
        ),
    )
    calls = []
    page_rows = [
        [
            {
                "purchased_at": "2026-11-12T12:00:00+00:00",
                "order_id": "10000000-0000-0000-0000-000000000001",
                "user_id": "40000000-0000-0000-0000-000000000001",
                "line_id": uuid4(),
                "product_id": f"20000000-0000-0000-0000-00000000000{index}",
                "quantity": 1,
            }
            for index in (1, 2)
        ],
        [
            {
                "purchased_at": "2026-11-12T12:00:00+00:00",
                "order_id": "10000000-0000-0000-0000-000000000001",
                "user_id": "40000000-0000-0000-0000-000000000001",
                "line_id": uuid4(),
                "product_id": f"20000000-0000-0000-0000-00000000000{index}",
                "quantity": 1,
            }
            for index in (3, 4)
        ],
        [{
            "purchased_at": "2026-11-12T12:00:00+00:00",
            "order_id": "10000000-0000-0000-0000-000000000001",
            "user_id": "40000000-0000-0000-0000-000000000001",
            "line_id": uuid4(),
            "product_id": "20000000-0000-0000-0000-000000000005",
            "quantity": 1,
        }],
    ]

    def purchase_page(db, *, cutoff, after, page_size):
        calls.append((after, page_size))
        return page_rows[len(calls) - 1]

    monkeypatch.setattr(recommendation_service, "purchase_rows_page", purchase_page)
    monkeypatch.setattr(recommendation_service, "count_delivered_rows", lambda db, cutoff: 5)
    monkeypatch.setattr(recommendation_service, "count_catalog_rows", lambda db: 1)
    monkeypatch.setattr(recommendation_service, "catalog_rows_page", lambda db, **kwargs: [{
        "product_id": "20000000-0000-0000-0000-000000000001",
        "name": "Product",
        "description": None,
        "category_id": "30000000-0000-0000-0000-000000000001",
        "category_path": ["Category"],
        "brand_id": None,
        "brand_name": None,
        "attributes": {"color": "blue"},
        "product_status": "approved",
        "shop_status": "active",
        "variant_status": True,
        "available_stock": 1,
    }])

    class UploadClient:
        def __init__(self):
            self.uploads = []

        def stage_dataset(self, metadata):
            return {"dataset_id": str(uuid4())}

        def upload_dataset_batch(self, dataset_id, kind, index, payload):
            self.uploads.append((kind, index, payload))

        def finalize_dataset(self, dataset_id):
            return {"dataset_id": dataset_id, "status": "ready"}

    client = UploadClient()
    result = recommendation_service._upload_dataset_snapshot(
        db, lookback_days=30, client=client,
    )

    assert result["status"] == "ready"
    assert calls[0] == (None, page_size)
    assert calls[1][0] == (
        datetime.fromisoformat(page_rows[0][-1]["purchased_at"]),
        UUID(page_rows[0][-1]["order_id"]),
        page_rows[0][-1]["line_id"],
    )
    assert calls[1][1] == page_size
    assert calls[2][0] == (
        datetime.fromisoformat(page_rows[1][-1]["purchased_at"]),
        UUID(page_rows[1][-1]["order_id"]),
        page_rows[1][-1]["line_id"],
    )
    assert calls[2][1] == page_size
    assert [(kind, index) for kind, index, _ in client.uploads] == [
        ("purchases", 0), ("purchases", 1), ("purchases", 2), ("catalog", 0),
    ]
    assert all(
        "line_id" not in pq.read_table(BytesIO(payload)).column_names
        for _, _, payload in client.uploads
    )


def test_training_job_polls_remote_status_and_persists_terminal_result(db, monkeypatch):
    use_request_db_for_background(monkeypatch, db)
    remote_job_id = str(uuid4())
    calls = []

    def handler(request):
        calls.append(request.url.path)
        if request.url.path.endswith("/training-jobs"):
            return httpx.Response(202, json={"job_id": remote_job_id, "status": "queued"})
        return httpx.Response(200, json={
            "job_id": remote_job_id, "status": "succeeded", "model_version": "rec-demo",
            "artifact_path": "models/rec-demo.json",
            "evaluation_status": "evaluated",
            "evaluation": {"metrics": {"recall_at_10": 0.4}},
        })

    install_recommendation_transport(monkeypatch, handler)
    job = TrainingJob(
        requested_by=uuid4(), dataset_id=str(uuid4()), max_features=1, k=10,
        status="queued", stage="queued", events=[],
    )
    db.add(job)
    db.commit()
    run_training_job(job.id)
    db.refresh(job)
    assert job.status == "running"
    refresh_training_job(job.id)
    db.refresh(job)

    assert job.status == "succeeded"
    assert job.result["model_version"] == "rec-demo"
    assert job.result["remote_job_id"] == remote_job_id
    assert job.result["evaluation_status"] == "evaluated"
    assert job.result["evaluation"] == {"metrics": {"recall_at_10": 0.4}}
    assert calls == ["/api/v1/training-jobs", f"/api/v1/training-jobs/{remote_job_id}"]


def test_training_job_does_not_mark_timeout_as_success(db, monkeypatch):
    use_request_db_for_background(monkeypatch, db)
    install_recommendation_transport(monkeypatch, lambda request: (_ for _ in ()).throw(
        httpx.ConnectTimeout("unavailable", request=request)
    ))
    job = TrainingJob(
        requested_by=uuid4(), dataset_id=str(uuid4()), max_features=1, k=10,
        status="queued", stage="queued", events=[],
    )
    db.add(job)
    db.commit()

    run_training_job(job.id)
    db.refresh(job)

    assert job.status == "failed"
    assert "Recommendation unavailable" in job.error
    assert job.finished_at is not None
