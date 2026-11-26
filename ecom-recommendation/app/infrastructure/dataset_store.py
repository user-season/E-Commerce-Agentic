"""File-backed persistence for validated dataset snapshots."""

import json
import os
import shutil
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
            return self.get_staged(dataset_id)

    def stage(self, dataset_id: UUID, metadata: dict[str, Any]) -> None:
        self._write_json(self._root / f"{dataset_id}.staging.json", {"dataset_id": str(dataset_id), "status": "uploading", "metadata": metadata, "batches": {"purchases": [], "catalog": []}})

    def get_staged(self, dataset_id: UUID) -> dict[str, Any] | None:
        try:
            with (self._root / f"{dataset_id}.staging.json").open(encoding="utf-8") as file:
                return json.load(file)
        except FileNotFoundError:
            return None

    def save_batch(self, dataset_id: UUID, kind: str, index: int, payload: bytes) -> None:
        target = self._root / str(dataset_id) / kind / f"{index}.parquet"
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".{target.name}.tmp")
        try:
            temporary.write_bytes(payload)
            temporary.replace(target)
            staged = self.get_staged(dataset_id)
            if staged is not None:
                batches = dict(staged.get("batches", {}))
                batches[kind] = sorted(set(batches.get(kind, [])) | {index})
                staged["batches"] = batches
                self._write_json(self._root / f"{dataset_id}.staging.json", staged)
        finally:
            temporary.unlink(missing_ok=True)

    def get_batch(self, dataset_id: UUID, kind: str, index: int) -> bytes | None:
        try:
            return (self._root / str(dataset_id) / kind / f"{index}.parquet").read_bytes()
        except FileNotFoundError:
            return None

    def list_batches(self, dataset_id: UUID, kind: str) -> list[int]:
        staged = self.get_staged(dataset_id)
        return sorted(staged.get("batches", {}).get(kind, [])) if staged else []

    def finalize(self, dataset_id: UUID, document: dict[str, Any]) -> None:
        self.save(dataset_id, document)

    def delete_batch(self, dataset_id: UUID, kind: str, index: int) -> None:
        (self._root / str(dataset_id) / kind / f"{index}.parquet").unlink(missing_ok=True)

    def delete_staged(self, dataset_id: UUID) -> None:
        (self._root / f"{dataset_id}.staging.json").unlink(missing_ok=True)

    def delete(self, dataset_id: UUID) -> bool:
        snapshot_path = self._root / f"{dataset_id}.json"
        staging_path = self._root / f"{dataset_id}.staging.json"
        batches_dir = self._root / str(dataset_id)
        existed = snapshot_path.exists() or staging_path.exists() or batches_dir.exists()
        if not existed:
            return False
        snapshot_path.unlink(missing_ok=True)
        staging_path.unlink(missing_ok=True)
        if batches_dir.exists():
            shutil.rmtree(batches_dir, ignore_errors=True)
        return True

    def _write_json(self, target: Path, document: dict[str, Any]) -> None:
        self._root.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".{target.name}.tmp")
        try:
            with temporary.open("w", encoding="utf-8") as file:
                json.dump(document, file, ensure_ascii=False, separators=(",", ":"))
                file.flush()
                os.fsync(file.fileno())
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
