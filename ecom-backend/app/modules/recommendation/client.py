"""HTTP adapter for the standalone Recommendation service."""

from typing import Any
from uuid import UUID

import httpx

from app.core.config import get_settings


class RecommendationServiceError(RuntimeError):
    """Recommendation service did not return a usable response."""


class RecommendationClient:
    def __init__(self, *, transport: httpx.BaseTransport | None = None):
        settings = get_settings()
        if not settings.RECOMMENDATION_BASE_URL or not settings.RECOMMENDATION_API_KEY:
            raise RecommendationServiceError("Recommendation integration is not configured")
        self._base_url = settings.RECOMMENDATION_BASE_URL.rstrip("/")
        self._api_key = settings.RECOMMENDATION_API_KEY.get_secret_value()
        self._timeout = httpx.Timeout(settings.RECOMMENDATION_TIMEOUT_SECONDS)
        self._transport = transport

    def create_dataset(self, snapshot: dict[str, Any]) -> dict[str, Any]:
        result = self._request("POST", "/datasets", json=snapshot)
        return self._validate_dataset_response(result, "ready")

    def stage_dataset(self, metadata: dict[str, Any]) -> dict[str, Any]:
        result = self._request("POST", "/datasets/staging", json=metadata)
        return self._validate_dataset_response(result, "uploading")

    def upload_dataset_batch(self, dataset_id: str, kind: str, index: int, payload: bytes) -> dict[str, Any]:
        self._validate_dataset_id(dataset_id)
        if kind not in {"purchases", "catalog"} or index < 0:
            raise RecommendationServiceError("Invalid Recommendation dataset batch path")
        result = self._request(
            "PUT",
            f"/datasets/{dataset_id}/batches/{kind}/{index}",
            content=payload,
            headers={"Content-Type": "application/vnd.apache.parquet"},
        )
        if result.get("dataset_id") != dataset_id or result.get("batch_index") != index:
            raise RecommendationServiceError("Recommendation returned an invalid dataset batch response")
        return result

    def finalize_dataset(self, dataset_id: str) -> dict[str, Any]:
        self._validate_dataset_id(dataset_id)
        result = self._request("POST", f"/datasets/{dataset_id}/finalize")
        finalized = self._validate_dataset_response(result, "ready")
        if finalized["dataset_id"] != dataset_id:
            raise RecommendationServiceError("Recommendation returned an invalid dataset response")
        return finalized

    @staticmethod
    def _validate_dataset_response(result: dict[str, Any], expected_status: str) -> dict[str, Any]:
        dataset_id = result.get("dataset_id")
        if result.get("status") != expected_status or not isinstance(dataset_id, str):
            raise RecommendationServiceError("Recommendation returned an invalid dataset response")
        RecommendationClient._validate_dataset_id(dataset_id)
        return result

    @staticmethod
    def _validate_dataset_id(dataset_id: str) -> None:
        try:
            UUID(dataset_id)
        except ValueError as exc:
            raise RecommendationServiceError("Recommendation returned an invalid dataset ID") from exc

    def list_models(self) -> list[dict[str, Any]]:
        return self._request_list("GET", "/models")

    def get_model(self, model_version: str) -> dict[str, Any]:
        return self._request("GET", f"/models/{self._model_version(model_version)}")

    def delete_model(self, model_version: str) -> None:
        self._send("DELETE", f"/models/{self._model_version(model_version)}")

    def activate_model(self, model_version: str) -> dict[str, Any]:
        return self._request(
            "PUT", "/deployments/active", json={"model_version": self._model_version(model_version)},
        )

    def get_active_model(self) -> dict[str, Any]:
        return self._request("GET", "/deployments/active")

    def recommend(
        self, seed_product_ids: list[str], exclude_product_ids: list[str], limit: int,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/recommendations",
            json={
                "seed_product_ids": seed_product_ids,
                "exclude_product_ids": exclude_product_ids,
                "limit": limit,
            },
        )

    @staticmethod
    def _model_version(model_version: str) -> str:
        if not model_version.startswith("rec-") or len(model_version) > 100:
            raise RecommendationServiceError("Invalid Recommendation model version")
        if any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for char in model_version):
            raise RecommendationServiceError("Invalid Recommendation model version")
        return model_version

    def _request_list(self, method: str, path: str) -> list[dict[str, Any]]:
        payload = self._send(method, path)
        if not isinstance(payload, list) or any(not isinstance(item, dict) for item in payload):
            raise RecommendationServiceError("Recommendation returned an invalid model list")
        return payload

    def get_dataset(self, dataset_id: str) -> dict[str, Any]:
        try:
            UUID(dataset_id)
        except ValueError as exc:
            raise RecommendationServiceError("Invalid Recommendation dataset ID") from exc
        result = self._request("GET", f"/datasets/{dataset_id}")
        if result.get("dataset_id") != dataset_id or result.get("status") != "ready":
            raise RecommendationServiceError("Recommendation returned an invalid dataset response")
        return result

    def delete_dataset(self, dataset_id: str) -> None:
        self._validate_dataset_id(dataset_id)
        self._send("DELETE", f"/datasets/{dataset_id}")

    def create_training_job(self, dataset_id: str) -> dict[str, Any]:
        try:
            UUID(dataset_id)
        except ValueError as exc:
            raise RecommendationServiceError("Invalid Recommendation dataset ID") from exc
        result = self._request("POST", "/training-jobs", json={"dataset_id": dataset_id})
        remote_job_id = result.get("job_id")
        if not isinstance(remote_job_id, str):
            raise RecommendationServiceError("Recommendation returned an invalid training job response")
        try:
            UUID(remote_job_id)
        except ValueError as exc:
            raise RecommendationServiceError("Recommendation returned an invalid training job ID") from exc
        return result

    def get_training_job(self, job_id: str) -> dict[str, Any]:
        try:
            UUID(job_id)
        except ValueError as exc:
            raise RecommendationServiceError("Invalid Recommendation training job ID") from exc
        result = self._request("GET", f"/training-jobs/{job_id}")
        if result.get("job_id") != job_id or result.get("status") not in {
            "queued", "running", "succeeded", "failed",
        }:
            raise RecommendationServiceError("Recommendation returned an invalid training job status")
        return result

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        payload = self._send(method, path, **kwargs)
        if not isinstance(payload, dict):
            raise RecommendationServiceError("Recommendation returned an invalid response")
        return payload

    def _send(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            with httpx.Client(
                base_url=self._base_url,
                headers={"X-API-Key": self._api_key},
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                response = client.request(method, f"/api/v1{path}", **kwargs)
                response.raise_for_status()
                if response.status_code == 204 or not response.content:
                    return None
                return response.json()
        except httpx.TimeoutException as exc:
            raise RecommendationServiceError("Recommendation unavailable: request timed out") from exc
        except httpx.RequestError as exc:
            raise RecommendationServiceError("Recommendation unavailable: connection failed") from exc
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code
            detail = ""
            try:
                error_body = exc.response.json()
                raw_detail = error_body.get("detail") if isinstance(error_body, dict) else None
                if isinstance(raw_detail, dict):
                    detail = str(raw_detail.get("code", ""))
            except ValueError:
                pass
            suffix = f" ({detail})" if detail else ""
            raise RecommendationServiceError(f"Recommendation returned HTTP {status_code}{suffix}") from exc
        except ValueError as exc:
            raise RecommendationServiceError("Recommendation returned invalid JSON") from exc
