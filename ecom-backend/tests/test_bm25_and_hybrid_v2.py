"""Unit tests for Vietnamese BM25F ranker, exact vector hydration, and sort-aware Weighted RRF."""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID, uuid4

from app.modules.catalog import repository as catalog_repo

from app.modules.catalog.bm25_search import (
    BM25FDocument,
    BM25FIndex,
    clear_bm25f_index_cache,
    fold_vn_accents,
)
from app.modules.catalog.hybrid_search import hybrid_public_products
from app.modules.catalog.models import Brand, Category, Product, ProductVariant
from app.modules.inventory.models import Inventory
from app.modules.sellers.seller_models import Shop


def test_bm25f_field_weights_unaccent_and_fuzzy_typo_tolerance():
    id_laptop = uuid4()
    id_sleeve = uuid4()
    id_phone = uuid4()
    id_fryer = uuid4()

    index = BM25FIndex([
        BM25FDocument(
            product_id=id_sleeve,
            name="Túi chống sốc laptop 14 inch cao cấp",
            brand="TechCase",
            category="Phụ kiện",
            description="Túi đựng bảo vệ laptop chống nước nhiều ngăn tiện lợi",
        ),
        BM25FDocument(
            product_id=id_laptop,
            name="Laptop văn phòng DemoBook 14",
            brand="DemoTech",
            category="Laptop",
            description="Máy tính xách tay mỏng nhẹ RAM 16GB SSD 512GB",
        ),
        BM25FDocument(
            product_id=id_phone,
            name="Điện thoại Samsung Galaxy A55 5G",
            brand="Samsung",
            category="Điện thoại",
            description="Màn hình AMOLED sắc nét pin 5000mAh",
        ),
        BM25FDocument(
            product_id=id_fryer,
            name="Nồi chiên không dầu 5L",
            brand="LockHome",
            category="Đồ gia dụng",
            description="Chiên nướng ít dầu tốt cho sức khỏe gia đình",
        ),
    ])

    # 1. Field weighting + prefix/category boost: real Laptop decisively outranks Laptop Sleeve
    laptop_hits = index.search("laptop")
    assert [pid for pid, _ in laptop_hits[:2]] == [id_laptop, id_sleeve]

    # 2. Vietnamese accent folding (including đ -> d): unaccented query matches accented Vietnamese
    assert fold_vn_accents("Điện thoại Đen") == "dien thoai den"
    unaccent_phone = index.search("dien thoai samsung")
    assert unaccent_phone and unaccent_phone[0][0] == id_phone
    unaccent_fryer = index.search("noi chien khong dau")
    assert unaccent_fryer and unaccent_fryer[0][0] == id_fryer

    # 3. Light typo tolerance via character 3-gram fuzzy expansion
    typo_samsung = index.search("samsng")
    assert typo_samsung and typo_samsung[0][0] == id_phone
    typo_laptop = index.search("laptpo")
    assert typo_laptop and typo_laptop[0][0] == id_laptop


def test_hybrid_search_bm25_mode_sort_awareness_and_vector_fallback(client, db):
    clear_bm25f_index_cache()
    from tests.test_marketplace_flow import register_and_login

    owner_id, _ = register_and_login(client, "bm25-seller@example.com")
    cat_laptop = Category(name="Laptop", slug="bm25-laptop", is_active=True)
    cat_acc = Category(name="Phụ kiện", slug="bm25-acc", is_active=True)
    brand_demo = Brand(name="DemoBook", slug="bm25-demobook")
    shop = Shop(owner_id=UUID(owner_id), name="BM25 Tech Shop", slug="bm25-tech-shop", status="active")
    db.add_all([cat_laptop, cat_acc, brand_demo, shop])
    db.flush()

    p_sleeve = Product(
        shop_id=shop.id,
        category_id=cat_acc.id,
        name="Túi chống sốc laptop 14 inch",
        slug="tui-chong-soc-laptop-bm25",
        description="Túi chống sốc dành cho laptop",
        status="approved",
    )
    p_laptop_expensive = Product(
        shop_id=shop.id,
        category_id=cat_laptop.id,
        brand_id=brand_demo.id,
        name="Laptop văn phòng DemoBook Pro",
        slug="laptop-demobook-pro-bm25",
        description="Laptop hiệu năng cao",
        status="approved",
    )
    p_laptop_cheap = Product(
        shop_id=shop.id,
        category_id=cat_laptop.id,
        brand_id=brand_demo.id,
        name="Laptop văn phòng DemoBook Lite",
        slug="laptop-demobook-lite-bm25",
        description="Laptop mỏng nhẹ giá tốt",
        status="approved",
    )
    db.add_all([p_sleeve, p_laptop_expensive, p_laptop_cheap])
    db.flush()

    variants = [
        ProductVariant(product_id=p_sleeve.id, sku="SLV-1", price=Decimal(250000), is_active=True),
        ProductVariant(product_id=p_laptop_expensive.id, sku="LAP-PRO", price=Decimal(22000000), is_active=True),
        ProductVariant(product_id=p_laptop_cheap.id, sku="LAP-LITE", price=Decimal(14000000), is_active=True),
    ]
    db.add_all(variants)
    db.flush()
    db.add_all([Inventory(variant_id=v.id, quantity_on_hand=10, quantity_reserved=0) for v in variants])
    db.commit()

    # 1. BM25F mode via HTTP endpoint ranks real laptops above laptop sleeve
    resp = client.get("/api/v1/products", params={"search": "laptop", "search_mode": "bm25"})
    assert resp.status_code == 200
    ids = [item["id"] for item in resp.json()["items"]]
    assert ids[2] == str(p_sleeve.id)
    assert set(ids[:2]) == {str(p_laptop_expensive.id), str(p_laptop_cheap.id)}

    # 2. Explicit sort=price_asc MUST be respected (not overwritten by RRF score)
    class _BrokenEmbedder:
        is_configured = True
        model = "test-model"
        dimensions = 3

        def embed_text(self, _text: str):
            raise RuntimeError("upstream down")

    asc_page = hybrid_public_products(
        db,
        search="laptop",
        sort="price_asc",
        search_mode="hybrid",
        embedding_client=_BrokenEmbedder(),
    )
    prices_asc = [item.min_price for item in asc_page["items"]]
    assert prices_asc == sorted(prices_asc)
    assert asc_page["items"][0].id == p_sleeve.id

    desc_page = hybrid_public_products(
        db,
        search="laptop",
        sort="price_desc",
        search_mode="hybrid",
        embedding_client=_BrokenEmbedder(),
    )
    prices_desc = [item.min_price for item in desc_page["items"]]
    assert prices_desc == sorted(prices_desc, reverse=True)
    assert desc_page["items"][0].id == p_laptop_expensive.id

    # 3. Even when embedding upstream fails, hybrid falls back to BM25F (handles unaccented Vietnamese!)
    unaccent_page = hybrid_public_products(
        db,
        search="tui chong soc",
        search_mode="hybrid",
        embedding_client=_BrokenEmbedder(),
    )
    assert unaccent_page["total"] == 1
    assert unaccent_page["items"][0].id == p_sleeve.id

    # 4. Exact product_ids hydration + SQL hard filter + empty-list short-circuit
    hydrated = catalog_repo.public_products(
        db,
        category_id=None,
        search=None,
        page=1,
        page_size=10,
        product_ids=[p_laptop_cheap.id, p_sleeve.id],
        min_price=Decimal(1000000),
    )
    assert hydrated["total"] == 1
    assert hydrated["items"][0].id == p_laptop_cheap.id
    empty_hydrated = catalog_repo.public_products(
        db,
        category_id=None,
        search=None,
        page=1,
        page_size=10,
        product_ids=[],
    )
    assert empty_hydrated["total"] == 0 and empty_hydrated["items"] == []
