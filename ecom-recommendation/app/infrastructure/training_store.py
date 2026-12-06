"""File-backed persistence for training jobs and generated artifacts."""

import json
import os
from pathlib import Path
from typing import Any
from uuid import UUID


class TrainingStore:
    """Persist job records and artifact documents beneath the artifact root."""

    def __init__(self, root: Path):
        self._root = root
        self._jobs = root / "training-jobs"
        self._artifacts = root / "models"

    def save_job(self, job_id: UUID, document: dict[str, Any]) -> None:
        self._write(self._jobs / f"{job_id}.json", document)

    def get_job(self, job_id: UUID) -> dict[str, Any] | None:
        return self._read(self._jobs / f"{job_id}.json")

    def claim_next_job(self) -> dict[str, Any] | None:
        return None

    def save_artifact(self, model_version: str, document: dict[str, Any]) -> str:
        self._validate_model_version(model_version)
        relative_path = Path("models") / f"{model_version}.json"
        self._write(self._artifacts / f"{model_version}.json", document)
        return relative_path.as_posix()

    def get_artifact(self, model_version: str) -> dict[str, Any] | None:
        self._validate_model_version(model_version)
        try:
            return self._read(self._artifacts / f"{model_version}.json")
        except (json.JSONDecodeError, OSError):
            return {}

    def list_artifacts(self) -> list[dict[str, Any]]:
        if not self._artifacts.exists():
            return []
        artifacts = []
        for path in sorted(self._artifacts.glob("rec-*.json")):
            try:
                document = self._read(path)
            except json.JSONDecodeError:
                continue
            if document is not None:
                artifacts.append(document)
        return artifacts

    def delete_artifact(self, model_version: str) -> bool:
        self._validate_model_version(model_version)
        path = self._artifacts / f"{model_version}.json"
        if not path.exists():
            return False
        path.unlink(missing_ok=True)
        return True

    def save_active_deployment(self, document: dict[str, Any]) -> None:
        self._write(self._root / "deployments" / "active.json", document)

    def get_active_deployment(self) -> dict[str, Any] | None:
        try:
            return self._read(self._root / "deployments" / "active.json")
        except (json.JSONDecodeError, OSError):
            return {}

    @staticmethod
    def _validate_model_version(model_version: str) -> None:
        if (
            not model_version.startswith("rec-")
            or len(model_version) > 100
            or any(
                character not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
                for character in model_version
            )
        ):
            raise ValueError("Invalid model version")

    @staticmethod
    def _read(path: Path) -> dict[str, Any] | None:
        try:
            with path.open(encoding="utf-8") as file:
                return json.load(file)
        except FileNotFoundError:
            return None

    @staticmethod
    def _write(path: Path, document: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f".{path.stem}.tmp")
        try:
            with temporary.open("w", encoding="utf-8") as file:
                json.dump(document, file, ensure_ascii=False, separators=(",", ":"))
                file.flush()
                os.fsync(file.fileno())
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
