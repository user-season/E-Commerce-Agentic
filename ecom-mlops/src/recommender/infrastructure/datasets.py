"""Portable validated JSON snapshots; no backend ORM dependency or pickle."""

import json
import math
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from uuid import UUID

from recommender.domain import Dataset, Interaction, Product
from recommender.serialization import dataset_bytes


def timestamp(value: str) -> datetime:
    result = datetime.fromisoformat(value)
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("Timestamps must include a timezone")
    return result


def save_dataset(dataset: Dataset, path: Path) -> None:
    # A snapshot is immutable: avoid accidentally overwriting the training source.
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(dataset_bytes(dataset))


def load_dataset(path: Path) -> Dataset:
    raw = json.loads(path.read_text(encoding="utf-8"))
    captured_at = timestamp(raw["captured_at"])
    products = tuple(Product(**p) for p in raw["products"])
    identifiers = [p.product_id for p in products]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Duplicate product IDs")
    for p in products:
        if any(not isinstance(v, str) for v in asdict(p).values()):
            raise ValueError("Product fields must be strings")
        UUID(p.product_id)
    interactions = []
    known = set(identifiers)
    for event in raw["interactions"]:
        event = dict(event)
        event["occurred_at"] = timestamp(event["occurred_at"])
        interaction = Interaction(**event)
        UUID(interaction.user_id)
        if interaction.product_id not in known:
            raise ValueError("Interaction references an unknown product")
        if not math.isfinite(interaction.weight) or interaction.weight <= 0:
            raise ValueError("Interaction weight must be positive and finite")
        if interaction.occurred_at > captured_at:
            raise ValueError("Interaction occurs after snapshot capture")
        interactions.append(interaction)
    return Dataset(products, tuple(interactions), captured_at)
