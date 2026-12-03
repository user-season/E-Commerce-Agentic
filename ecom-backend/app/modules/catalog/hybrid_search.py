"""Hybrid catalog search combining SQL keyword search and pgvector cosine search via RRF."""

from __future__ import annotations

import logging
import math
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.catalog import repository
from app.modules.catalog.embedding_cache import (
    QueryEmbeddingCache,
    get_query_embedding_cache,
    normalize_embedding_query,
)
from app.modules.catalog.embedding_client import EmbeddingClient
from app.modules.catalog.embedding_models import ProductEmbedding

logger = logging.getLogger(__name__)
_RRF_K = 60.0
_CANDIDATE_POOL = 50
_MIN_COSINE_SIMILARITY = 0.20


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


def _vector_rank_product_ids(
    db: Session,
    query_vector: list[float],
    *,
    limit: int = _CANDIDATE_POOL,
) -> list[UUID]:
    dialect = db.bind.dialect.name if db.bind is not None else "sqlite"
    if dialect == "postgresql":
        vec_literal = "[" + ",".join(f"{x:.8f}" for x in query_vector) + "]"
        rows = db.execute(
            text(
                """
                SELECT product_id, 1 - (embedding <=> CAST(:qvec AS vector)) AS sim
                FROM product_embeddings
                ORDER BY embedding <=> CAST(:qvec AS vector)
                LIMIT :lim
                """
            ),
            {"qvec": vec_literal, "lim": limit},
        ).all()
        return [row[0] for row in rows if (row[1] or 0.0) >= _MIN_COSINE_SIMILARITY]

    # SQLite fallback (used in unit tests) computes cosine similarity in Python.
    rows = db.scalars(select(ProductEmbedding)).all()
    scored = [
        (row.product_id, _cosine_similarity(query_vector, row.embedding))
        for row in rows
    ]
    scored = [pair for pair in scored if pair[1] >= _MIN_COSINE_SIMILARITY]
    scored.sort(key=lambda pair: pair[1], reverse=True)
    return [pid for pid, _ in scored[:limit]]


def hybrid_public_products(
    db: Session,
    category_id: UUID | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 20,
    sort: str = "newest",
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    min_rating: Decimal | None = None,
    min_sold: int | None = None,
    brand: str | None = None,
    attributes: dict[str, str] | None = None,
    in_stock: bool | None = None,
    shop_id: UUID | None = None,
    *,
    search_mode: str = "hybrid",
    embedding_base_url: str | None = None,
    embedding_api_key: str | None = None,
    embedding_client: EmbeddingClient | None = None,
    query_cache: QueryEmbeddingCache | None = None,
):
    """Run hybrid RRF search when enabled and configured, gracefully falling back to keyword."""
    cleaned_search = (search or "").strip()
    if search_mode != "hybrid" or not cleaned_search:
        return repository.public_products(
            db, category_id, search, page, page_size, sort, min_price, max_price,
            min_rating, min_sold, brand, attributes, in_stock, shop_id,
        )

    settings = get_settings()
    embedder = embedding_client or EmbeddingClient.from_settings(
        base_url=embedding_base_url,
        api_key=embedding_api_key,
        read_timeout=settings.EMBEDDING_SEARCH_READ_TIMEOUT_SECONDS,
        use_shared_pool=True,
    )
    if not embedder.is_configured:
        return repository.public_products(
            db, category_id, search, page, page_size, sort, min_price, max_price,
            min_rating, min_sold, brand, attributes, in_stock, shop_id,
        )

    active_cache = query_cache if query_cache is not None else (
        get_query_embedding_cache() if embedding_client is None else None
    )

    try:
        if active_cache is not None:
            cache_key = (
                str(getattr(embedder, "model", settings.EMBEDDING_MODEL)),
                int(getattr(embedder, "dimensions", settings.EMBEDDING_DIMENSIONS)),
                normalize_embedding_query(cleaned_search),
            )
            query_vector = active_cache.get_or_compute(
                cache_key,
                lambda: embedder.embed_text(cleaned_search),
                wait_timeout=settings.EMBEDDING_SEARCH_READ_TIMEOUT_SECONDS + 1.0,
            )
        else:
            query_vector = embedder.embed_text(cleaned_search)
        vec_ids = _vector_rank_product_ids(db, query_vector, limit=_CANDIDATE_POOL)
    except Exception as exc:
        logger.warning("Hybrid vector search unavailable; falling back to keyword: %s", exc)
        return repository.public_products(
            db, category_id, search, page, page_size, sort, min_price, max_price,
            min_rating, min_sold, brand, attributes, in_stock, shop_id,
        )

    if not vec_ids:
        return repository.public_products(
            db, category_id, search, page, page_size, sort, min_price, max_price,
            min_rating, min_sold, brand, attributes, in_stock, shop_id,
        )

    kw_page = repository.public_products(
        db, category_id, cleaned_search, 1, _CANDIDATE_POOL, sort, min_price, max_price,
        min_rating, min_sold, brand, attributes, in_stock, shop_id,
    )
    # Fetch filtered pool without keyword filter to hydrate semantic-only matches with exact hard filters.
    filtered_pool = repository.public_products(
        db, category_id, None, 1, 100, sort, min_price, max_price,
        min_rating, min_sold, brand, attributes, in_stock, shop_id,
    )
    by_id = {item.id: item for item in filtered_pool["items"]}
    for item in kw_page["items"]:
        by_id.setdefault(item.id, item)

    scores: dict[UUID, float] = {}
    for rank, item in enumerate(kw_page["items"], start=1):
        scores[item.id] = scores.get(item.id, 0.0) + 1.0 / (_RRF_K + rank)
    for rank, pid in enumerate(vec_ids, start=1):
        if pid in by_id:
            scores[pid] = scores.get(pid, 0.0) + 1.0 / (_RRF_K + rank)

    ranked_ids = sorted(scores, key=lambda pid: scores[pid], reverse=True)
    ranked_items = [by_id[pid] for pid in ranked_ids]
    total = len(ranked_items)
    start = (page - 1) * page_size
    return {
        "items": ranked_items[start : start + page_size],
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": math.ceil(total / page_size) if total else 0,
    }
