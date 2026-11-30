"""OpenAI-compatible embedding client (configured for OpenRouter qwen/qwen3-embedding-8b)."""

from __future__ import annotations

import logging
import math
from collections.abc import Sequence

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _normalize_vector(raw: Sequence[float], target_dim: int) -> list[float]:
    """Truncate MRL vectors to `target_dim` and L2-normalize for cosine search."""
    vec = [float(x) for x in raw[:target_dim]]
    norm = math.sqrt(sum(x * x for x in vec))
    if norm > 0.0:
        return [x / norm for x in vec]
    return vec


class EmbeddingClient:
    """Calls an OpenAI-compatible `/embeddings` endpoint with explicit base_url and api_key."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str = "qwen/qwen3-embedding-8b",
        dimensions: int = 1536,
        timeout: float = 15.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key.strip()
        self.model = model.strip() or "qwen/qwen3-embedding-8b"
        self.dimensions = dimensions
        self.timeout = timeout

    @classmethod
    def from_settings(
        cls,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        dimensions: int | None = None,
    ) -> EmbeddingClient:
        settings = get_settings()
        return cls(
            base_url=(base_url or settings.EMBEDDING_API_BASE).strip(),
            api_key=(
                api_key
                if api_key is not None
                else settings.EMBEDDING_API_KEY.get_secret_value()
            ).strip(),
            model=(model or settings.EMBEDDING_MODEL).strip(),
            dimensions=dimensions or settings.EMBEDDING_DIMENSIONS,
            timeout=settings.EMBEDDING_TIMEOUT_SECONDS,
        )

    @property
    def is_configured(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        if not self.is_configured:
            raise RuntimeError("Embedding client requires base_url, api_key, and model")

        payload = {
            "model": self.model,
            "input": list(texts),
            "dimensions": self.dimensions,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://naoh-shop.local",
            "X-Title": "NAOH Shop Hybrid Search",
        }
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(
                f"{self.base_url}/embeddings",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            body = response.json()

        data = sorted(body.get("data") or [], key=lambda item: item.get("index", 0))
        if len(data) != len(texts):
            raise RuntimeError("Embedding API returned mismatched vector count")
        return [_normalize_vector(item["embedding"], self.dimensions) for item in data]

    def embed_text(self, text: str) -> list[float]:
        return self.embed_texts([text])[0]
