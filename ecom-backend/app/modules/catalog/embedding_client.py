"""OpenAI-compatible embedding client with reusable HTTP connection pooling."""

from __future__ import annotations

import logging
import math
import threading
from collections.abc import Sequence
from typing import Self

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_POOL_LOCK = threading.Lock()
_SHARED_HTTP_CLIENTS: dict[tuple[float, float, int, int, float], httpx.Client] = {}


def _normalize_vector(raw: Sequence[float], target_dim: int) -> list[float]:
    """Truncate MRL vectors to `target_dim` and L2-normalize for cosine search."""
    vec = [float(x) for x in raw[:target_dim]]
    norm = math.sqrt(sum(x * x for x in vec))
    if norm > 0.0:
        return [x / norm for x in vec]
    return vec


def _build_timeout(read_timeout: float, connect_timeout: float = 2.5) -> httpx.Timeout:
    return httpx.Timeout(
        timeout=read_timeout,
        connect=min(connect_timeout, read_timeout),
        read=read_timeout,
        write=min(5.0, read_timeout),
        pool=min(2.0, read_timeout),
    )


def _create_httpx_client(
    *,
    timeout: httpx.Timeout | float,
    limits: httpx.Limits,
) -> httpx.Client:
    try:
        return httpx.Client(timeout=timeout, limits=limits)
    except TypeError:
        # Preserve compatibility with lightweight test doubles monkeypatching httpx.Client(timeout=...).
        return httpx.Client(timeout=timeout)


def get_shared_embedding_http_client(
    *,
    read_timeout: float | None = None,
    connect_timeout: float = 2.5,
) -> httpx.Client:
    """Return a process-wide thread-safe pooled httpx.Client keyed by timeout and pool limits."""
    settings = get_settings()
    resolved_read = float(
        read_timeout if read_timeout is not None else settings.EMBEDDING_SEARCH_READ_TIMEOUT_SECONDS
    )
    resolved_connect = min(float(connect_timeout), resolved_read)
    pool_key = (
        resolved_read,
        resolved_connect,
        settings.EMBEDDING_POOL_MAX_CONNECTIONS,
        settings.EMBEDDING_POOL_MAX_KEEPALIVE,
        float(settings.EMBEDDING_POOL_KEEPALIVE_EXPIRY),
    )
    with _POOL_LOCK:
        client = _SHARED_HTTP_CLIENTS.get(pool_key)
        if client is None or getattr(client, "is_closed", False):
            limits = httpx.Limits(
                max_connections=settings.EMBEDDING_POOL_MAX_CONNECTIONS,
                max_keepalive_connections=settings.EMBEDDING_POOL_MAX_KEEPALIVE,
                keepalive_expiry=settings.EMBEDDING_POOL_KEEPALIVE_EXPIRY,
            )
            client = _create_httpx_client(
                timeout=_build_timeout(resolved_read, resolved_connect),
                limits=limits,
            )
            _SHARED_HTTP_CLIENTS[pool_key] = client
        return client


def close_shared_embedding_http_client() -> None:
    """Close and clear all shared pooled embedding HTTP clients (called on FastAPI shutdown)."""
    with _POOL_LOCK:
        clients = list(_SHARED_HTTP_CLIENTS.values())
        _SHARED_HTTP_CLIENTS.clear()
    for client in clients:
        try:
            client.close()
        except (httpx.HTTPError, OSError, RuntimeError) as exc:
            logger.warning("Failed to close shared embedding HTTP client cleanly: %s", exc)


class EmbeddingClient:
    """Calls an OpenAI-compatible `/embeddings` endpoint using a reusable pooled HTTP client."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str = "qwen/qwen3-embedding-8b",
        dimensions: int = 1536,
        timeout: float = 15.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key.strip()
        self.model = model.strip() or "qwen/qwen3-embedding-8b"
        self.dimensions = dimensions
        self.timeout = timeout
        self._external_http_client = http_client
        self._owned_http_client: httpx.Client | None = None
        self._client_lock = threading.Lock()

    @classmethod
    def from_settings(
        cls,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        dimensions: int | None = None,
        read_timeout: float | None = None,
        use_shared_pool: bool = False,
    ) -> EmbeddingClient:
        settings = get_settings()
        resolved_timeout = float(
            read_timeout if read_timeout is not None else settings.EMBEDDING_TIMEOUT_SECONDS
        )
        shared_client = (
            get_shared_embedding_http_client(read_timeout=resolved_timeout)
            if use_shared_pool
            else None
        )
        return cls(
            base_url=(base_url or settings.EMBEDDING_API_BASE).strip(),
            api_key=(
                api_key
                if api_key is not None
                else settings.EMBEDDING_API_KEY.get_secret_value()
            ).strip(),
            model=(model or settings.EMBEDDING_MODEL).strip(),
            dimensions=dimensions or settings.EMBEDDING_DIMENSIONS,
            timeout=resolved_timeout,
            http_client=shared_client,
        )

    @property
    def is_configured(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)

    def _get_http_client(self) -> httpx.Client:
        if self._external_http_client is not None:
            return self._external_http_client
        with self._client_lock:
            if self._owned_http_client is None or getattr(self._owned_http_client, "is_closed", False):
                settings = get_settings()
                limits = httpx.Limits(
                    max_connections=settings.EMBEDDING_POOL_MAX_CONNECTIONS,
                    max_keepalive_connections=settings.EMBEDDING_POOL_MAX_KEEPALIVE,
                    keepalive_expiry=settings.EMBEDDING_POOL_KEEPALIVE_EXPIRY,
                )
                self._owned_http_client = _create_httpx_client(
                    timeout=_build_timeout(self.timeout),
                    limits=limits,
                )
            return self._owned_http_client

    def close(self) -> None:
        """Close the internally owned httpx.Client (leaves externally managed pools open)."""
        with self._client_lock:
            client = self._owned_http_client
            self._owned_http_client = None
        if client is not None and hasattr(client, "close"):
            client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> bool:
        self.close()
        return False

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
        client = self._get_http_client()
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
