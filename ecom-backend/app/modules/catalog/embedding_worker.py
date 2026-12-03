"""Background worker polling the database every second to embed unindexed approved products."""

from __future__ import annotations

import argparse
import logging
import signal
import time
from datetime import datetime, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.modules.catalog.embedding_client import EmbeddingClient
from app.modules.catalog.embedding_models import ProductEmbedding
from app.modules.catalog.embedding_sync import (
    build_product_embedding_text,
    compute_content_hash,
)
from app.modules.catalog.models import Brand, Category, Product

logger = logging.getLogger(__name__)


def find_products_needing_embedding(
    db: Session,
    *,
    model: str,
    limit: int = 16,
) -> list[tuple[Product, str | None, str | None, ProductEmbedding | None]]:
    """Return approved products with missing, stale-model, or outdated embeddings."""
    return list(
        db.execute(
            select(Product, Category.name, Brand.name, ProductEmbedding)
            .join(Category, Category.id == Product.category_id)
            .outerjoin(Brand, Brand.id == Product.brand_id)
            .outerjoin(ProductEmbedding, ProductEmbedding.product_id == Product.id)
            .where(
                Product.status == "approved",
                or_(
                    ProductEmbedding.product_id.is_(None),
                    ProductEmbedding.model != model,
                    Product.updated_at > ProductEmbedding.updated_at,
                ),
            )
            .order_by(Product.updated_at.desc(), Product.id.asc())
            .limit(max(1, limit))
        ).all()
    )


def process_embedding_tick(
    db: Session,
    *,
    embedder: EmbeddingClient,
    batch_size: int = 16,
) -> int:
    """Embed up to `batch_size` unindexed approved products in one polling tick."""
    rows = find_products_needing_embedding(db, model=embedder.model, limit=batch_size)
    if not rows:
        return 0

    to_embed: list[tuple[Product, ProductEmbedding | None, str, str]] = []
    touched_only = False
    now = datetime.now(timezone.utc)

    for product, category_name, brand_name, existing in rows:
        text = build_product_embedding_text(
            product,
            category_name=category_name,
            brand_name=brand_name,
        )
        digest = compute_content_hash(text, embedder.model)
        if existing is not None and existing.content_hash == digest and existing.model == embedder.model:
            # Product updated_at changed without changing embedded text; bump timestamp to skip next tick.
            existing.updated_at = now
            touched_only = True
            continue
        to_embed.append((product, existing, text, digest))

    if not to_embed:
        if touched_only:
            db.commit()
        return 0

    vectors = embedder.embed_texts([item[2] for item in to_embed])
    for (product, existing, _, digest), vector in zip(to_embed, vectors, strict=True):
        if existing is None:
            db.add(
                ProductEmbedding(
                    product_id=product.id,
                    model=embedder.model,
                    content_hash=digest,
                    embedding=vector,
                    updated_at=now,
                )
            )
        else:
            existing.model = embedder.model
            existing.content_hash = digest
            existing.embedding = vector
            existing.updated_at = now
    db.commit()
    return len(to_embed)


def run_worker_loop(
    *,
    base_url: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
    poll_interval: float = 1.0,
    batch_size: int = 16,
    max_ticks: int | None = None,
) -> None:
    """Continuously poll PostgreSQL every `poll_interval` seconds and embed pending products."""
    from app.db.session import SessionLocal

    embedder = EmbeddingClient.from_settings(base_url=base_url, api_key=api_key, model=model)
    if not embedder.is_configured:
        raise RuntimeError(
            "Embedding worker requires --base-url and --api-key (or EMBEDDING_API_BASE / EMBEDDING_API_KEY)"
        )

    stop_requested = False

    def _handle_signal(signum, _frame):
        nonlocal stop_requested
        logger.info("Embedding worker received signal %s; shutting down cleanly...", signum)
        stop_requested = True

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    logger.info(
        "Embedding worker started (model=%s, base_url=%s, interval=%.2fs, batch_size=%d)",
        embedder.model,
        embedder.base_url,
        poll_interval,
        batch_size,
    )
    ticks = 0
    error_backoff = 0.0
    try:
        while not stop_requested:
            ticks += 1
            try:
                with SessionLocal() as db:
                    embedded = process_embedding_tick(db, embedder=embedder, batch_size=batch_size)
                if embedded > 0:
                    logger.info("Embedded %d approved product(s) using %s", embedded, embedder.model)
                error_backoff = 0.0
            except Exception as exc:
                error_backoff = min(30.0, max(2.0, error_backoff * 2.0 or 2.0))
                logger.warning("Embedding tick failed (%s); retrying in %.1fs", exc, error_backoff)

            if max_ticks is not None and ticks >= max_ticks:
                break
            sleep_seconds = error_backoff if error_backoff > 0 else max(0.2, poll_interval)
            time.sleep(sleep_seconds)
    finally:
        embedder.close()

    logger.info("Embedding worker stopped.")


def _main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description="Background worker that embeds approved products every second.")
    parser.add_argument("--base-url", default=None, help="Embedding API base URL (e.g. https://openrouter.ai/api/v1)")
    parser.add_argument("--api-key", default=None, help="Embedding API key")
    parser.add_argument("--model", default=None, help="Embedding model (default: qwen/qwen3-embedding-8b)")
    parser.add_argument("--interval", type=float, default=1.0, help="Polling interval in seconds (default: 1.0)")
    parser.add_argument("--batch-size", type=int, default=16, help="Max products embedded per tick (default: 16)")
    args = parser.parse_args()

    run_worker_loop(
        base_url=args.base_url,
        api_key=args.api_key,
        model=args.model,
        poll_interval=args.interval,
        batch_size=args.batch_size,
    )


if __name__ == "__main__":
    _main()
