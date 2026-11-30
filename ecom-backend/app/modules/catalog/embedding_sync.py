"""Synchronize and backfill pgvector embeddings for catalog products."""

from __future__ import annotations

import argparse
import hashlib
import logging
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.catalog.embedding_client import EmbeddingClient
from app.modules.catalog.embedding_models import ProductEmbedding
from app.modules.catalog.models import Brand, Category, Product

logger = logging.getLogger(__name__)


def build_product_embedding_text(
    product: Product,
    *,
    category_name: str | None = None,
    brand_name: str | None = None,
) -> str:
    parts = [f"Sản phẩm: {product.name}"]
    if brand_name:
        parts.append(f"Thương hiệu: {brand_name}")
    if category_name:
        parts.append(f"Danh mục: {category_name}")
    if product.description:
        parts.append(f"Mô tả: {product.description[:1200]}")
    return "\n".join(parts)


def compute_content_hash(text: str, model: str) -> str:
    return hashlib.sha256(f"{model}::{text}".encode("utf-8")).hexdigest()


def sync_product_embedding(
    db: Session,
    product_id: UUID,
    *,
    base_url: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
    client: EmbeddingClient | None = None,
) -> bool:
    """Upsert embedding for a single approved product; returns True if updated."""
    embedder = client or EmbeddingClient.from_settings(
        base_url=base_url,
        api_key=api_key,
        model=model,
    )
    if not embedder.is_configured:
        return False

    row = db.execute(
        select(Product, Category.name, Brand.name)
        .join(Category, Category.id == Product.category_id)
        .outerjoin(Brand, Brand.id == Product.brand_id)
        .where(Product.id == product_id)
    ).first()
    if row is None:
        return False
    product, category_name, brand_name = row
    if product.status != "approved":
        return False

    text = build_product_embedding_text(
        product,
        category_name=category_name,
        brand_name=brand_name,
    )
    digest = compute_content_hash(text, embedder.model)
    existing = db.get(ProductEmbedding, product.id)
    if existing and existing.content_hash == digest and existing.model == embedder.model:
        return False

    try:
        vector = embedder.embed_text(text)
    except Exception as exc:
        logger.warning("Failed to embed product %s: %s", product.id, exc)
        return False

    if existing is None:
        db.add(
            ProductEmbedding(
                product_id=product.id,
                model=embedder.model,
                content_hash=digest,
                embedding=vector,
            )
        )
    else:
        existing.model = embedder.model
        existing.content_hash = digest
        existing.embedding = vector
    db.commit()
    return True


def backfill_product_embeddings(
    db: Session,
    *,
    base_url: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
    batch_size: int = 32,
    client: EmbeddingClient | None = None,
) -> dict[str, int]:
    """Batch-embed all approved products missing or out-of-date embeddings."""
    embedder = client or EmbeddingClient.from_settings(
        base_url=base_url,
        api_key=api_key,
        model=model,
    )
    if not embedder.is_configured:
        raise RuntimeError("Set --base-url and --api-key (or EMBEDDING_API_BASE / EMBEDDING_API_KEY)")

    rows = db.execute(
        select(Product, Category.name, Brand.name)
        .join(Category, Category.id == Product.category_id)
        .outerjoin(Brand, Brand.id == Product.brand_id)
        .where(Product.status == "approved")
    ).all()

    pending: list[tuple[Product, str, str]] = []
    skipped = 0
    for product, category_name, brand_name in rows:
        text = build_product_embedding_text(
            product,
            category_name=category_name,
            brand_name=brand_name,
        )
        digest = compute_content_hash(text, embedder.model)
        existing = db.get(ProductEmbedding, product.id)
        if existing and existing.content_hash == digest and existing.model == embedder.model:
            skipped += 1
            continue
        pending.append((product, text, digest))

    updated = 0
    for offset in range(0, len(pending), max(1, batch_size)):
        chunk = pending[offset : offset + max(1, batch_size)]
        vectors = embedder.embed_texts([item[1] for item in chunk])
        for (product, _, digest), vector in zip(chunk, vectors, strict=True):
            existing = db.get(ProductEmbedding, product.id)
            if existing is None:
                db.add(
                    ProductEmbedding(
                        product_id=product.id,
                        model=embedder.model,
                        content_hash=digest,
                        embedding=vector,
                    )
                )
            else:
                existing.model = embedder.model
                existing.content_hash = digest
                existing.embedding = vector
            updated += 1
        db.commit()

    return {"total_approved": len(rows), "updated": updated, "skipped": skipped}


def _main() -> None:
    parser = argparse.ArgumentParser(description="Backfill pgvector product embeddings.")
    parser.add_argument("--base-url", default=None, help="Embedding API base URL (e.g. https://openrouter.ai/api/v1)")
    parser.add_argument("--api-key", default=None, help="Embedding API key")
    parser.add_argument("--model", default=None, help="Embedding model (default: qwen/qwen3-embedding-8b)")
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args()

    from app.db.session import SessionLocal

    with SessionLocal() as db:
        stats = backfill_product_embeddings(
            db,
            base_url=args.base_url,
            api_key=args.api_key,
            model=args.model,
            batch_size=args.batch_size,
        )
        print(f"Embedding backfill completed: {stats}")


if __name__ == "__main__":
    _main()
