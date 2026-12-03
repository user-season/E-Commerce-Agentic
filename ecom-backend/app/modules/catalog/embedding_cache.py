"""Thread-safe bounded TTL-LRU query embedding cache with Unicode NFC normalization and singleflight."""

from __future__ import annotations

import threading
import time
import unicodedata
from collections import OrderedDict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from app.core.config import get_settings

EmbeddingCacheKey = tuple[str, int, str]


def normalize_embedding_query(text: str) -> str:
    """Canonicalize Vietnamese/Unicode search text (NFC, lowercase, collapsed whitespace)."""
    return unicodedata.normalize("NFC", " ".join(text.strip().lower().split()))


@dataclass
class _InFlightComputation:
    """Coordination slot so concurrent misses for the same key share one upstream API call."""

    event: threading.Event = field(default_factory=threading.Event)
    result: tuple[float, ...] | None = None
    error: BaseException | None = None


class QueryEmbeddingCache:
    """In-process thread-safe TTL-LRU cache with singleflight request coalescing."""

    def __init__(
        self,
        *,
        max_entries: int = 2048,
        ttl_seconds: float = 3600.0,
    ) -> None:
        self.max_entries = max(0, max_entries)
        self.ttl_seconds = max(0.0, ttl_seconds)
        self._lock = threading.Lock()
        self._store: OrderedDict[EmbeddingCacheKey, tuple[float, tuple[float, ...]]] = OrderedDict()
        self._in_flight: dict[EmbeddingCacheKey, _InFlightComputation] = {}
        self._hits = 0
        self._misses = 0
        self._coalesced_hits = 0

    @property
    def enabled(self) -> bool:
        return self.max_entries > 0 and self.ttl_seconds > 0.0

    def _get_locked(self, key: EmbeddingCacheKey, now: float) -> tuple[float, ...] | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, vector = entry
        if now >= expires_at:
            self._store.pop(key, None)
            return None
        self._store.move_to_end(key)
        return vector

    def _set_locked(self, key: EmbeddingCacheKey, vector: tuple[float, ...], now: float) -> None:
        if not self.enabled:
            return
        self._store[key] = (now + self.ttl_seconds, vector)
        self._store.move_to_end(key)
        while len(self._store) > self.max_entries:
            self._store.popitem(last=False)

    def get(self, key: EmbeddingCacheKey) -> list[float] | None:
        if not self.enabled:
            return None
        now = time.monotonic()
        with self._lock:
            vector = self._get_locked(key, now)
            if vector is None:
                return None
            self._hits += 1
            return list(vector)

    def set(self, key: EmbeddingCacheKey, vector: Sequence[float]) -> None:
        if not self.enabled:
            return
        frozen = tuple(float(x) for x in vector)
        with self._lock:
            self._set_locked(key, frozen, time.monotonic())

    def get_or_compute(
        self,
        key: EmbeddingCacheKey,
        compute: Callable[[], Sequence[float]],
        *,
        wait_timeout: float = 10.0,
    ) -> list[float]:
        """Return cached embedding or coalesce concurrent callers into a single upstream compute."""
        if not self.enabled:
            return list(compute())

        now = time.monotonic()
        with self._lock:
            cached = self._get_locked(key, now)
            if cached is not None:
                self._hits += 1
                return list(cached)

            existing_flight = self._in_flight.get(key)
            if existing_flight is None:
                flight = _InFlightComputation()
                self._in_flight[key] = flight
                self._misses += 1
                is_leader = True
            else:
                flight = existing_flight
                is_leader = False

        if not is_leader:
            finished = flight.event.wait(timeout=max(0.1, wait_timeout))
            if finished:
                if flight.error is not None:
                    raise flight.error
                if flight.result is not None:
                    with self._lock:
                        self._coalesced_hits += 1
                    return list(flight.result)
            # Timed out waiting for leader; compute independently as safe fallback.
            return list(compute())

        try:
            computed = tuple(float(x) for x in compute())
            flight.result = computed
            with self._lock:
                self._set_locked(key, computed, time.monotonic())
            return list(computed)
        except BaseException as exc:
            flight.error = exc
            raise
        finally:
            with self._lock:
                if self._in_flight.get(key) is flight:
                    self._in_flight.pop(key, None)
            flight.event.set()

    def clear(self) -> None:
        with self._lock:
            self._store.clear()
            self._hits = 0
            self._misses = 0
            self._coalesced_hits = 0

    def stats(self) -> dict[str, int]:
        with self._lock:
            return {
                "entries": len(self._store),
                "hits": self._hits,
                "misses": self._misses,
                "coalesced_hits": self._coalesced_hits,
            }


_CACHE_LOCK = threading.Lock()
_SHARED_CACHE: QueryEmbeddingCache | None = None


def get_query_embedding_cache() -> QueryEmbeddingCache:
    """Return the process-wide L1 query embedding cache configured from Settings."""
    global _SHARED_CACHE
    with _CACHE_LOCK:
        if _SHARED_CACHE is None:
            settings = get_settings()
            _SHARED_CACHE = QueryEmbeddingCache(
                max_entries=settings.EMBEDDING_CACHE_MAX_ENTRIES,
                ttl_seconds=settings.EMBEDDING_CACHE_TTL_SECONDS,
            )
        return _SHARED_CACHE


def reset_query_embedding_cache() -> None:
    """Clear and reset the shared query embedding cache (for tests and shutdown)."""
    global _SHARED_CACHE
    with _CACHE_LOCK:
        if _SHARED_CACHE is not None:
            _SHARED_CACHE.clear()
        _SHARED_CACHE = None
