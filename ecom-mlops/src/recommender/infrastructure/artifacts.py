"""Immutable, checksummed model bundles and an atomic deployment pointer."""

import hashlib
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

import numpy as np
from scipy import sparse

from recommender.model import ContentModel

_VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}\Z")


def validate_version(version: str) -> str:
    if not _VERSION.fullmatch(version) or version in {".", ".."}:
        raise ValueError("Invalid model version")
    return version


def write_json(path: Path, value: object) -> None:
    path.write_text(
        json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False), encoding="utf-8"
    )


class ArtifactStore:
    def __init__(self, root: Path):
        self.root = root

    def save(self, model: ContentModel, metadata: dict) -> Path:
        version = validate_version(model.version)
        self.root.mkdir(parents=True, exist_ok=True)
        destination = self.root / version
        if destination.exists():
            raise FileExistsError(f"Model {version} already exists")
        staging = Path(tempfile.mkdtemp(prefix=".building-", dir=self.root))
        try:
            sparse.save_npz(staging / "features.npz", model.features)
            write_json(
                staging / "ranking.json",
                {
                    "product_ids": model.product_ids,
                    "popularity": model.popularity.tolist(),
                    "histories": model.histories,
                },
            )
            checksums = {
                name: hashlib.sha256((staging / name).read_bytes()).hexdigest()
                for name in ("features.npz", "ranking.json")
            }
            write_json(
                staging / "manifest.json",
                {
                    "schema_version": 1,
                    "model_version": version,
                    "checksums": checksums,
                    "metadata": metadata,
                },
            )
            staging.rename(destination)
        finally:
            if staging.exists():
                shutil.rmtree(staging)
        return destination

    def resolve(self, version: str | None = None) -> str:
        if version is None:
            version = json.loads((self.root / "champion.json").read_text("utf-8"))["version"]
        return validate_version(version)

    def load(self, version: str | None = None) -> ContentModel:
        version = self.resolve(version)
        directory = self.root / version
        manifest = json.loads((directory / "manifest.json").read_text("utf-8"))
        if manifest["schema_version"] != 1 or manifest["model_version"] != version:
            raise ValueError("Unsupported model manifest")
        for name in ("features.npz", "ranking.json"):
            actual = hashlib.sha256((directory / name).read_bytes()).hexdigest()
            if actual != manifest["checksums"][name]:
                raise ValueError(f"Model checksum mismatch: {name}")
        raw = json.loads((directory / "ranking.json").read_text("utf-8"))
        features = sparse.load_npz(directory / "features.npz").tocsr()
        ids = tuple(raw["product_ids"])
        popularity = np.asarray(raw["popularity"], dtype=np.float64)
        if (
            not ids
            or len(set(ids)) != len(ids)
            or features.shape[0] != len(ids)
            or popularity.shape != (len(ids),)
            or not np.isfinite(features.data).all()
            or not np.isfinite(popularity).all()
        ):
            raise ValueError("Invalid model dimensions or scores")
        known = set(ids)
        for history in raw["histories"].values():
            if len(history) > 100 or not set(history).issubset(known):
                raise ValueError("Invalid user history")
            if any(not np.isfinite(w) or w <= 0 for w in history.values()):
                raise ValueError("Invalid history weight")
        return ContentModel(version, ids, features, popularity, raw["histories"])

    def get_metadata(self, version: str) -> dict:
        version = validate_version(version)
        return json.loads((self.root / version / "manifest.json").read_text("utf-8"))["metadata"]

    def promote(self, version: str) -> None:
        # Verify a complete bundle before making it visible to the next deployment.
        self.load(version)
        fd, name = tempfile.mkstemp(prefix=".champion-", dir=self.root)
        path = Path(name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump({"version": version}, stream)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(path, self.root / "champion.json")
        finally:
            path.unlink(missing_ok=True)
