"""Field-weighted Okapi BM25F lexical search with Vietnamese accent folding and trigram fuzzy fallback.

Implements Robertson & Zaragoza (2009) BM25F over structured catalog fields
(name > brand > category > description), supporting both accented Vietnamese (NFC)
and unaccented ASCII-folded queries, plus light typo tolerance via character 3-grams.
"""

from __future__ import annotations

import math
import re
import threading
import unicodedata
from collections import Counter
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.catalog.models import Brand, Category, Product
from app.modules.sellers.seller_models import Shop

_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)

# BM25F hyperparameters (Robertson & Zaragoza, 2009)
_BM25_K1 = 1.2
_FIELD_WEIGHTS: dict[str, float] = {
    "name": 3.0,
    "brand": 2.0,
    "category": 1.5,
    "description": 1.0,
}
_FIELD_B: dict[str, float] = {
    "name": 0.75,
    "brand": 0.50,
    "category": 0.50,
    "description": 0.75,
}
_FOLDED_DISCOUNT = 0.85
_FUZZY_DISCOUNT = 0.65
_FUZZY_MIN_TERM_LEN = 4
_FUZZY_MIN_SIMILARITY = 0.50
_PHRASE_NAME_BOOST = 0.25
_PREFIX_OR_CATEGORY_BOOST = 0.35
_MIN_RELATIVE_SCORE = 0.22


def normalize_vn_exact(text: str) -> str:
    """Unicode NFC + lowercase + collapsed whitespace, preserving Vietnamese diacritics."""
    nfc = unicodedata.normalize("NFC", text or "").lower()
    return " ".join(_TOKEN_RE.findall(nfc))


def fold_vn_accents(text: str) -> str:
    """Fold Vietnamese diacritics (including đ/Đ -> d) into lowercase ASCII tokens."""
    nfc = unicodedata.normalize("NFC", text or "").lower()
    mapped = nfc.replace("đ", "d")
    decomposed = unicodedata.normalize("NFD", mapped)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return " ".join(_TOKEN_RE.findall(stripped))


def _tokenize_exact(text: str) -> list[str]:
    return normalize_vn_exact(text).split()


def _tokenize_folded(text: str) -> list[str]:
    return fold_vn_accents(text).split()


def _char_trigrams(token: str) -> frozenset[str]:
    padded = f"^{token}$"
    if len(padded) < 3:
        return frozenset({padded})
    return frozenset(padded[i : i + 3] for i in range(len(padded) - 2))


def _dice_similarity(a: frozenset[str], b: frozenset[str]) -> float:
    if not a or not b:
        return 0.0
    return (2.0 * len(a & b)) / (len(a) + len(b))


@dataclass(frozen=True)
class BM25FDocument:
    """Structured public product representation for BM25F indexing."""

    product_id: UUID
    name: str
    brand: str = ""
    category: str = ""
    description: str = ""


class BM25FIndex:
    """Immutable in-memory BM25F index over approved catalog products."""

    def __init__(self, documents: list[BM25FDocument]) -> None:
        self._doc_count = len(documents)
        self._doc_ids: list[UUID] = []
        self._exact_names: list[str] = []
        self._folded_names: list[str] = []
        self._folded_categories: list[str] = []
        self._exact_postings: dict[str, list[tuple[int, float]]] = {}
        self._folded_postings: dict[str, list[tuple[int, float]]] = {}
        self._folded_trigrams: dict[str, frozenset[str]] = {}

        if not documents:
            return

        fields = tuple(_FIELD_WEIGHTS.keys())
        exact_tokens_by_doc: list[dict[str, list[str]]] = []
        folded_tokens_by_doc: list[dict[str, list[str]]] = []
        total_len_exact: dict[str, int] = {f: 0 for f in fields}
        total_len_folded: dict[str, int] = {f: 0 for f in fields}

        for doc in documents:
            self._doc_ids.append(doc.product_id)
            self._exact_names.append(normalize_vn_exact(doc.name))
            self._folded_names.append(fold_vn_accents(doc.name))
            self._folded_categories.append(fold_vn_accents(doc.category))
            raw_fields = {
                "name": doc.name,
                "brand": doc.brand,
                "category": doc.category,
                "description": doc.description[:1200],
            }
            doc_exact: dict[str, list[str]] = {}
            doc_folded: dict[str, list[str]] = {}
            for fname, value in raw_fields.items():
                etoks = _tokenize_exact(value)
                ftoks = _tokenize_folded(value)
                doc_exact[fname] = etoks
                doc_folded[fname] = ftoks
                total_len_exact[fname] += len(etoks)
                total_len_folded[fname] += len(ftoks)
            exact_tokens_by_doc.append(doc_exact)
            folded_tokens_by_doc.append(doc_folded)

        avgdl_exact = {f: max(1.0, total_len_exact[f] / self._doc_count) for f in fields}
        avgdl_folded = {f: max(1.0, total_len_folded[f] / self._doc_count) for f in fields}

        self._build_postings(exact_tokens_by_doc, avgdl_exact, self._exact_postings)
        self._build_postings(folded_tokens_by_doc, avgdl_folded, self._folded_postings)
        for term in self._folded_postings:
            if len(term) >= _FUZZY_MIN_TERM_LEN:
                self._folded_trigrams[term] = _char_trigrams(term)

    @staticmethod
    def _build_postings(
        tokens_by_doc: list[dict[str, list[str]]],
        avgdl: dict[str, float],
        target: dict[str, list[tuple[int, float]]],
    ) -> None:
        for doc_idx, field_map in enumerate(tokens_by_doc):
            pseudo_tf: dict[str, float] = {}
            for fname, tokens in field_map.items():
                if not tokens:
                    continue
                b = _FIELD_B[fname]
                weight = _FIELD_WEIGHTS[fname]
                norm_factor = (1.0 - b) + b * (len(tokens) / avgdl[fname])
                scale = weight / max(norm_factor, 1e-6)
                for term, count in Counter(tokens).items():
                    pseudo_tf[term] = pseudo_tf.get(term, 0.0) + count * scale
            for term, tf_val in pseudo_tf.items():
                target.setdefault(term, []).append((doc_idx, tf_val))

    def _idf(self, df: int) -> float:
        return math.log(1.0 + (self._doc_count - df + 0.5) / (df + 0.5))

    def _fuzzy_expand(self, term: str) -> list[tuple[str, float]]:
        if len(term) < _FUZZY_MIN_TERM_LEN:
            return []
        q_grams = _char_trigrams(term)
        matches: list[tuple[str, float]] = []
        for vocab_term, v_grams in self._folded_trigrams.items():
            if abs(len(vocab_term) - len(term)) > 2:
                continue
            sim = _dice_similarity(q_grams, v_grams)
            if sim >= _FUZZY_MIN_SIMILARITY:
                matches.append((vocab_term, sim))
        matches.sort(key=lambda pair: pair[1], reverse=True)
        return matches[:3]

    def search(self, query: str, *, limit: int = 50) -> list[tuple[UUID, float]]:
        """Return up to `limit` `(product_id, bm25f_score)` pairs sorted descending."""
        if not self._doc_count:
            return []
        exact_q = normalize_vn_exact(query)
        folded_q = fold_vn_accents(query)
        exact_terms = exact_q.split()[:12]
        folded_terms = folded_q.split()[:12]
        if not folded_terms:
            return []

        scores: dict[int, float] = {}
        seen_pairs = list(dict.fromkeys(zip(exact_terms, folded_terms, strict=False)))

        for exact_term, folded_term in seen_pairs:
            exact_hits = self._exact_postings.get(exact_term)
            folded_hits = self._folded_postings.get(folded_term)

            exact_doc_scores: dict[int, float] = {}
            if exact_hits:
                idf = self._idf(len(exact_hits))
                for doc_idx, tf_val in exact_hits:
                    exact_doc_scores[doc_idx] = idf * (tf_val / (_BM25_K1 + tf_val))

            if folded_hits:
                idf_f = self._idf(len(folded_hits))
                for doc_idx, tf_val in folded_hits:
                    folded_score = _FOLDED_DISCOUNT * idf_f * (tf_val / (_BM25_K1 + tf_val))
                    best = max(exact_doc_scores.get(doc_idx, 0.0), folded_score)
                    scores[doc_idx] = scores.get(doc_idx, 0.0) + best
            elif exact_doc_scores:
                for doc_idx, sc in exact_doc_scores.items():
                    scores[doc_idx] = scores.get(doc_idx, 0.0) + sc
            else:
                for fuzzy_term, sim in self._fuzzy_expand(folded_term):
                    f_hits = self._folded_postings.get(fuzzy_term)
                    if not f_hits:
                        continue
                    idf_fz = self._idf(len(f_hits))
                    weight = _FUZZY_DISCOUNT * sim
                    for doc_idx, tf_val in f_hits:
                        scores[doc_idx] = scores.get(doc_idx, 0.0) + weight * idf_fz * (
                            tf_val / (_BM25_K1 + tf_val)
                        )

        if not scores:
            return []

        # Apply phrase / prefix / exact category boosts so core products outrank accessories.
        for doc_idx, base_score in list(scores.items()):
            boost = 1.0
            fname = self._folded_names[doc_idx]
            if folded_q and folded_q in fname:
                boost += _PHRASE_NAME_BOOST
                if fname.startswith(folded_q):
                    boost += _PREFIX_OR_CATEGORY_BOOST
            if folded_q and self._folded_categories[doc_idx] == folded_q:
                boost += _PREFIX_OR_CATEGORY_BOOST
            scores[doc_idx] = base_score * boost

        ranked = sorted(scores.items(), key=lambda pair: pair[1], reverse=True)
        min_score = ranked[0][1] * _MIN_RELATIVE_SCORE
        filtered = [pair for pair in ranked if pair[1] >= min_score][:limit]
        return [(self._doc_ids[doc_idx], round(score, 6)) for doc_idx, score in filtered]


_INDEX_LOCK = threading.Lock()
_CACHED_INDEX_KEY: tuple[int, int, str] | None = None
_CACHED_INDEX: BM25FIndex | None = None


def clear_bm25f_index_cache() -> None:
    """Reset the process-wide BM25F index cache (used on shutdown or tests)."""
    global _CACHED_INDEX_KEY, _CACHED_INDEX
    with _INDEX_LOCK:
        _CACHED_INDEX_KEY = None
        _CACHED_INDEX = None


def _get_or_build_bm25f_index(db: Session) -> BM25FIndex:
    global _CACHED_INDEX_KEY, _CACHED_INDEX
    count_val, max_updated = db.execute(
        select(func.count(Product.id), func.max(Product.updated_at)).where(
            Product.status == "approved"
        )
    ).one()
    bind_key = id(db.get_bind()) if db.get_bind() is not None else 0
    fingerprint = (bind_key, int(count_val or 0), str(max_updated or ""))

    with _INDEX_LOCK:
        if _CACHED_INDEX is not None and _CACHED_INDEX_KEY == fingerprint:
            return _CACHED_INDEX

    rows = db.execute(
        select(Product.id, Product.name, Product.description, Brand.name, Category.name)
        .join(Category, Category.id == Product.category_id)
        .join(Shop, Shop.id == Product.shop_id)
        .outerjoin(Brand, Brand.id == Product.brand_id)
        .where(
            Product.status == "approved",
            Category.is_active.is_(True),
            Shop.status == "active",
            Shop.is_on_vacation.is_(False),
        )
    ).all()
    docs = [
        BM25FDocument(
            product_id=pid,
            name=name or "",
            description=desc or "",
            brand=brand_name or "",
            category=cat_name or "",
        )
        for pid, name, desc, brand_name, cat_name in rows
    ]
    index = BM25FIndex(docs)
    with _INDEX_LOCK:
        _CACHED_INDEX_KEY = fingerprint
        _CACHED_INDEX = index
    return index


def bm25f_rank_product_ids(
    db: Session,
    query: str,
    *,
    limit: int = 50,
) -> list[tuple[UUID, float]]:
    """Rank approved public products using Vietnamese BM25F + unaccent + trigram fuzzy fallback."""
    index = _get_or_build_bm25f_index(db)
    return index.search(query, limit=limit)
