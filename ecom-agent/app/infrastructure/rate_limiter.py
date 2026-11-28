"""Rate limiter protocol and in-memory sliding-window implementation."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Protocol
from uuid import UUID


class RateLimiter(Protocol):
    """Interface for per-user request throttling (swap in-memory for Redis when scaling)."""

    def allow(self, user_id: UUID) -> bool: ...


class UserRateLimiter:
    """In-memory sliding-window rate limiter with periodic stale-key pruning."""

    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[UUID, deque[float]] = defaultdict(deque)
        self._ops = 0

    def _prune_stale_users(self, cutoff: float) -> None:
        empty_keys = [
            uid for uid, bucket in self._hits.items()
            if not bucket or bucket[-1] <= cutoff
        ]
        for uid in empty_keys:
            self._hits.pop(uid, None)

    def allow(self, user_id: UUID) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        self._ops += 1
        if self._ops % 256 == 0:
            self._prune_stale_users(cutoff)
        bucket = self._hits[user_id]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(now)
        return True
