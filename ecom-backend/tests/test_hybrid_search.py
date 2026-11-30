"""Tests for OpenRouter qwen/qwen3-embedding-8b client, backfill sync, and RRF Hybrid Search."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

import httpx

from app.modules.access.models import Role, UserRole
from app.modules.catalog.embedding_client import EmbeddingClient
from app.modules.catalog.embedding_models import ProductEmbedding
from app.modules.catalog.embedding_sync import backfill_product_embeddings
from app.modules.catalog.embedding_worker import process_embedding_tick
from app.modules.catalog.hybrid_search import hybrid_public_products
from app.modules.catalog.models import Category, Product, ProductVariant
from app.modules.inventory.models import Inventory
from app.modules.sellers.seller_models import Shop
from tests.test_marketplace_flow import register_and_login


def _make_admin(client, db, email: str = "hybrid-admin@example.com"):
    admin_id, headers = register_and_login(client, email)
    role = Role(code="ADMIN", name="Admin")
    db.add(role)
    db.flush()
    db.add(UserRole(user_id=UUID(admin_id), role_id=role.id))
    db.commit()
    return UUID(admin_id), headers


def _seed_catalog(db, owner_id: UUID):
    cat = Category(name="Gia dụng", slug="gia-dung", is_active=True)
    shop = Shop(owner_id=owner_id, name="Bếp Nhà", slug="bep-nha", status="active", is_on_vacation=False)
    db.add_all([cat, shop])
    db.flush()

    p_pot = Product(
        shop_id=shop.id,
        category_id=cat.id,
        name="Nồi chiên không dầu 5L",
        slug="noi-chien-khong-dau-5l",
        description="Thiết bị nấu ăn ít dầu mỡ, phù hợp cho gia đình",
        status="approved",
    )
    p_expensive = Product(
        shop_id=shop.id,
        category_id=cat.id,
        name="Bộ nồi cao cấp Đức 12 món",
        slug="bo-noi-cao-cap-duc",
        description="Bộ nồi inox nấu ăn cao cấp",
        status="approved",
    )
    db.add_all([p_pot, p_expensive])
    db.flush()

    v1 = ProductVariant(product_id=p_pot.id, sku="POT-5L", price=Decimal("790000"), is_active=True)
    v2 = ProductVariant(product_id=p_expensive.id, sku="POT-PRO", price=Decimal("3500000"), is_active=True)
    db.add_all([v1, v2])
    db.flush()
    db.add_all([
        Inventory(variant_id=v1.id, quantity_on_hand=10, quantity_reserved=0),
        Inventory(variant_id=v2.id, quantity_on_hand=5, quantity_reserved=0),
    ])
    db.commit()
    return p_pot, p_expensive


def test_embedding_client_calls_openrouter_with_explicit_base_url_and_api_key(monkeypatch):
    captured: dict = {}

    class _FakeHttpClient:
        def __init__(self, timeout):
            captured["timeout"] = timeout

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, *, headers, json):
            captured["url"] = url
            captured["headers"] = headers
            captured["json"] = json
            return httpx.Response(
                200,
                json={"data": [{"index": 0, "embedding": [3.0, 4.0, 0.0, 0.0]}]},
                request=httpx.Request("POST", url),
            )

    monkeypatch.setattr(httpx, "Client", _FakeHttpClient)
    client = EmbeddingClient(
        base_url="https://openrouter.ai/api/v1/",
        api_key="sk-or-test-key",
        model="qwen/qwen3-embedding-8b",
        dimensions=2,
    )
    vec = client.embed_text("quà tặng cho mẹ thích nấu ăn")
    assert captured["url"] == "https://openrouter.ai/api/v1/embeddings"
    assert captured["headers"]["Authorization"] == "Bearer sk-or-test-key"
    assert captured["json"]["model"] == "qwen/qwen3-embedding-8b"
    assert captured["json"]["dimensions"] == 2
    assert len(vec) == 2
    assert abs(vec[0] - 0.6) < 1e-6 and abs(vec[1] - 0.8) < 1e-6


def test_hybrid_search_retrieves_semantic_matches_and_enforces_hard_filters(client, db):
    admin_id, _ = _make_admin(client, db)
    p_pot, p_expensive = _seed_catalog(db, admin_id)

    class _FakeEmbedder:
        is_configured = True
        model = "qwen/qwen3-embedding-8b"

        def embed_texts(self, texts):
            return [self.embed_text(t) for t in texts]

        def embed_text(self, text):
            if "Nồi chiên" in text or "quà sinh nhật cho mẹ" in text:
                return [0.95, 0.05, 0.0]
            if "cao cấp" in text:
                return [0.90, 0.10, 0.0]
            return [0.0, 0.0, 1.0]

    fake = _FakeEmbedder()
    stats = backfill_product_embeddings(db, client=fake)
    assert stats == {"total_approved": 2, "updated": 2, "skipped": 0}
    assert db.get(ProductEmbedding, p_pot.id) is not None

    # Query has ZERO keyword overlap with "Nồi chiên không dầu", yet semantic match succeeds
    # AND hard max_price=1_000_000 filters out the 3.5M product!
    page = hybrid_public_products(
        db,
        search="quà sinh nhật cho mẹ",
        max_price=Decimal("1000000"),
        search_mode="hybrid",
        embedding_client=fake,
    )
    assert page["total"] == 1
    assert page["items"][0].id == p_pot.id
    assert page["items"][0].id != p_expensive.id

    # Second backfill run skips unchanged products (content_hash cache hit)
    stats_again = backfill_product_embeddings(db, client=fake)
    assert stats_again == {"total_approved": 2, "updated": 0, "skipped": 2}


def test_embedding_worker_tick_embeds_only_missing_or_updated_approved_products(client, db):
    admin_id, _ = _make_admin(client, db, email="worker-admin@example.com")
    p_pot, _ = _seed_catalog(db, admin_id)
    # Add a draft product that MUST be ignored by the worker.
    draft_product = Product(
        shop_id=p_pot.shop_id,
        category_id=p_pot.category_id,
        name="Sản phẩm nháp chưa duyệt",
        slug="san-pham-nhap-chua-duyet",
        status="draft",
    )
    db.add(draft_product)
    db.commit()

    calls: list[list[str]] = []

    class _CountingEmbedder:
        is_configured = True
        model = "qwen/qwen3-embedding-8b"

        def embed_texts(self, texts):
            calls.append(list(texts))
            return [[0.5, 0.5, 0.0] for _ in texts]

    embedder = _CountingEmbedder()
    # Tick 1: embeds the 2 approved products, ignores the draft product.
    assert process_embedding_tick(db, embedder=embedder, batch_size=16) == 2
    assert len(calls) == 1
    assert db.get(ProductEmbedding, draft_product.id) is None

    # Tick 2: nothing left to embed -> 0 API calls!
    assert process_embedding_tick(db, embedder=embedder, batch_size=16) == 0
    assert len(calls) == 1

    # Simulate product description edit -> worker re-embeds only the edited product.
    p_pot.description = "Mô tả mới cho nồi chiên không dầu 5L"
    p_pot.updated_at = datetime.now(timezone.utc) + timedelta(seconds=5)
    db.commit()

    assert process_embedding_tick(db, embedder=embedder, batch_size=16) == 1
    assert len(calls) == 2
