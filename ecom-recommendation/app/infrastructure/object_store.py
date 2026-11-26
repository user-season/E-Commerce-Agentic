"""Object storage adapters for Recommendation snapshots and model artifacts."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any


class LocalObjectStore:
    """Small local adapter retained for tests and non-Compose development."""

    def __init__(self, root: Path):
        self._root = root

    def put_json(self, object_key: str, document: dict[str, Any]) -> None:
        target = self._root / object_key
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".{target.name}.tmp")
        try:
            temporary.write_text(
                json.dumps(document, ensure_ascii=False, separators=(",", ":")),
                encoding="utf-8",
            )
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)

    def get_json(self, object_key: str) -> dict[str, Any] | None:
        try:
            return json.loads((self._root / object_key).read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None

    def put_bytes(self, object_key: str, payload: bytes, content_type: str) -> None:
        target = self._root / object_key
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".{target.name}.tmp")
        try:
            temporary.write_bytes(payload)
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)

    def get_bytes(self, object_key: str) -> bytes | None:
        try:
            return (self._root / object_key).read_bytes()
        except FileNotFoundError:
            return None

    def delete(self, object_key: str) -> None:
        (self._root / object_key).unlink(missing_ok=True)


class MinioObjectStore:
    """Private bucket adapter backed by MinIO or another S3-compatible service."""

    def __init__(
        self,
        endpoint: str,
        access_key: str,
        secret_key: str,
        bucket: str,
        secure: bool,
    ):
        from minio import Minio

        self._bucket = bucket
        self._client = Minio(
            endpoint,
            access_key=access_key,
            secret_key=secret_key,
            secure=secure,
        )
        if not self._client.bucket_exists(bucket):
            self._client.make_bucket(bucket)

    def put_json(self, object_key: str, document: dict[str, Any]) -> None:
        payload = json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self._client.put_object(
            self._bucket,
            object_key,
            io.BytesIO(payload),
            len(payload),
            content_type="application/json",
        )

    def get_json(self, object_key: str) -> dict[str, Any] | None:
        payload = self.get_bytes(object_key)
        return json.loads(payload) if payload is not None else None

    def put_bytes(self, object_key: str, payload: bytes, content_type: str) -> None:
        self._client.put_object(
            self._bucket,
            object_key,
            io.BytesIO(payload),
            len(payload),
            content_type=content_type,
        )

    def get_bytes(self, object_key: str) -> bytes | None:
        try:
            response = self._client.get_object(self._bucket, object_key)
        except Exception as exc:
            from minio.error import S3Error

            if isinstance(exc, S3Error) and exc.code in {"NoSuchKey", "NoSuchObject"}:
                return None
            raise
        try:
            return response.read()
        finally:
            response.close()
            response.release_conn()

    def delete(self, object_key: str) -> None:
        try:
            self._client.remove_object(self._bucket, object_key)
        except Exception as exc:
            from minio.error import S3Error

            if isinstance(exc, S3Error) and exc.code in {"NoSuchKey", "NoSuchObject"}:
                return
            raise
