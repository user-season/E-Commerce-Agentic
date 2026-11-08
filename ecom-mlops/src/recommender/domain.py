"""Framework-independent immutable records shared across adapters."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class Product:
    product_id: str
    name: str
    description: str = ""
    category: str = ""
    brand: str = ""


@dataclass(frozen=True)
class Interaction:
    user_id: str
    product_id: str
    occurred_at: datetime
    weight: float = 1.0


@dataclass(frozen=True)
class Dataset:
    products: tuple[Product, ...]
    interactions: tuple[Interaction, ...]
    captured_at: datetime


@dataclass(frozen=True)
class RankedItem:
    product_id: str
    score: float


@dataclass(frozen=True)
class Recommendation:
    items: tuple[RankedItem, ...]
    strategy: str
    model_version: str


class RankingModel(Protocol):
    version: str

    def recommend(
        self, user_id: str | None, limit: int, exclude: frozenset[str]
    ) -> Recommendation: ...

    def similar(self, product_id: str, limit: int, exclude: frozenset[str]) -> Recommendation: ...
