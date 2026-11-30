"""Query-expansion and graceful fallback helpers for Vietnamese product search."""

from __future__ import annotations

import re

_STOPWORDS = frozenset({
    "tôi", "mình", "bạn", "em", "anh", "chị", "muốn", "cần", "tìm", "mua", "cho",
    "giúp", "xem", "có", "nào", "không", "được", "loại", "mẫu", "sản", "phẩm",
    "cái", "chiếc", "tầm", "khoảng", "dưới", "trên", "giá", "rẻ", "tốt", "đẹp",
    "nhất", "hiện", "tại", "với", "và", "hoặc", "hay", "để", "đi", "mặc", "dùng",
})

_PRICE_NOISE_RE = re.compile(r"\b\d+\s*(k|nghìn|ngàn|tr|triệu|đ|vnd|vnđ)\b", re.IGNORECASE)
_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


def build_relaxed_queries(raw_query: str) -> list[str]:
    """Generate progressively relaxed Vietnamese search terms when exact search returns 0 hits."""
    cleaned = _PRICE_NOISE_RE.sub(" ", raw_query).strip()
    tokens = [tok for tok in _TOKEN_RE.findall(cleaned.lower()) if len(tok) >= 2]
    meaningful = [tok for tok in tokens if tok not in _STOPWORDS]
    if not meaningful:
        return []

    candidates: list[str] = []
    joined = " ".join(meaningful[:4])
    if joined and joined != raw_query.strip().lower():
        candidates.append(joined)
    if len(meaningful) >= 2:
        candidates.append(" ".join(meaningful[:2]))
    # Single strongest/longest core noun as last keyword fallback
    longest = max(meaningful, key=len)
    if longest not in candidates:
        candidates.append(longest)

    # Deduplicate preserving order
    return list(dict.fromkeys(candidates))[:3]
