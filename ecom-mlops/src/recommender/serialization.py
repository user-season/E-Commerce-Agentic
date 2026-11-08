"""Canonical dataset encoding shared by persistence and reproducibility checks."""

import hashlib
import json
from dataclasses import asdict

from recommender.domain import Dataset


def dataset_bytes(dataset: Dataset) -> bytes:
    return json.dumps(
        asdict(dataset),
        default=lambda x: x.isoformat(),
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def fingerprint(dataset: Dataset) -> str:
    return hashlib.sha256(dataset_bytes(dataset)).hexdigest()
