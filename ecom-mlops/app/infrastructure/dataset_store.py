"""File-backed persistence for validated dataset snapshots."""

import json
import os
from pathlib import Path
from typing import Any
from uuid import UUID


class DatasetStore:
    """Persist each dataset as one atomically replaced JSON document."""

    def __init__(self, root: Path):
        self._root = root / "datasets"

    def save(self, dataset_id: UUID, document: dict[str, Any]) -> None:
        self._root.mkdir(parents=True, exist_ok=True)
        target = self._root / f"{dataset_id}.json"
        temporary = self._root / f".{dataset_id}.tmp"
        try:
            with temporary.open("w", encoding="utf-8") as file:
                json.dump(document, file, ensure_ascii=False, separators=(",", ":"))
                file.flush()
                os.fsync(file.fileno())
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)

    def get(self, dataset_id: UUID) -> dict[str, Any] | None:
        path = self._root / f"{dataset_id}.json"
        try:
            with path.open(encoding="utf-8") as file:
                return json.load(file)
        except FileNotFoundError:
            return None
