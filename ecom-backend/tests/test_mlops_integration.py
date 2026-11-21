"""Backend-to-MLOps client, export, and remote job lifecycle tests."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr

from app.core.config import get_settings
from app.modules.catalog.models import Brand, Category, Product, ProductVariant
from app.modules.inventory.models import Inventory
from app.modules.recommendation import client as recommendation_client_module
from app.modules.recommendation.client import RecommendationClient, RecommendationServiceError
from app.modules.recommendation.models import DatasetExtractionJob, TrainingJob
from app.modules.recommendation.service import (
    extract_dataset,
    refresh_training_job,
    run_extraction_job,
    run_training_job,
)
from app.modules.orders.models import Order, OrderItem, ShopOrder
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


def test_mlops_client_uses_api_key_json_and_remote_contract(monkeypatch):
    observed = []

    def handler(request):
        observed.append(request)
        if request.url.path == "/api/v1/datasets":
            return httpx.Response(201, json={"dataset_id": str(uuid4()), "status": "ready"})
        if request.url.path == "/api/v1/training-jobs":
            return httpx.Response(202, json={"job_id": str(uuid4()), "status": "queued"})
        return httpx.Response(200, json={"job_id": request.url.path.rsplit("/", 1)[-1], "status": "succeeded"})

    install_recommendation_transport(monkeypatch, handler)
    gateway = RecommendationClient()
    dataset = gateway.create_dataset({"source": "backend_export"})
    submitted = gateway.create_training_job(dataset["dataset_id"])
    fetched = gateway.get_training_job(submitted["job_id"])

    assert dataset["status"] == "ready"
    assert submitted["status"] == "queued"
    assert fetched["status"] == "succeeded"
    assert all(request.headers["X-API-Key"] == "m" * 32 for request in observed)
    assert observed[1].read() == f'{{"dataset_id":"{dataset["dataset_id"]}"}}'.encode()


def test_mlops_client_translates_timeout_without_retry(monkeypatch):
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


def test_extraction_job_stores_remote_dataset_and_result(db, monkeypatch):
    use_request_db_for_background(monkeypatch, db)
    make_catalog_order(db)
    remote_id = str(uuid4())
    install_recommendation_transport(monkeypatch, lambda request: httpx.Response(
        201, json={"dataset_id": remote_id, "status": "ready", "metadata": {"purchase_row_count": 1}},
    ))
    job = DatasetExtractionJob(
        requested_by=uuid4(), dataset_id="pending", lookback_days=30,
        status="queued", stage="queued", events=[],
    )
    db.add(job)
    db.commit()

    run_extraction_job(job.id)
    db.refresh(job)

    assert job.dataset_id == remote_id
    assert job.status == "succeeded"
    assert job.result["metadata"]["purchase_row_count"] == 1
    assert job.finished_at is not None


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
