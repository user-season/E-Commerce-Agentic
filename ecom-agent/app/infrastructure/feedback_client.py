"""HTTP client forwarding assistant turn feedback (thumbs up/down) to ecom-backend."""

from __future__ import annotations

import httpx

from app.domain.actions import TurnFeedbackRequest, TurnFeedbackResponse
from app.infrastructure.backend.errors import CatalogNotFound, CatalogRequestError, CatalogUnavailable


class BackendFeedbackClient:
    def __init__(self, http_client: httpx.AsyncClient, base_url: str) -> None:
        self._http = http_client
        self._base = base_url.rstrip("/")

    async def submit(
        self,
        *,
        access_token: str,
        payload: TurnFeedbackRequest,
    ) -> TurnFeedbackResponse:
        try:
            response = await self._http.post(
                f"{self._base}/assistant/feedback",
                headers={"Authorization": f"Bearer {access_token}"},
                json=payload.model_dump(mode="json"),
            )
        except httpx.HTTPError as exc:
            raise CatalogUnavailable("Feedback service unreachable") from exc

        if response.status_code == 404:
            raise CatalogNotFound("Assistant turn not found")
        if response.status_code in (400, 401, 403, 422):
            raise CatalogRequestError("Unable to submit feedback for this turn")
        if response.status_code >= 500:
            raise CatalogUnavailable("Backend feedback error")
        return TurnFeedbackResponse.model_validate(response.json())
