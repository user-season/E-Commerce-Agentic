"""Shared authentication and API error helpers for versioned routes."""

import hmac
from typing import Annotated

from fastapi import Header, HTTPException, status

from app.core.config import Settings


def require_api_key(x_api_key: Annotated[str | None, Header()] = None) -> None:
    """Require the configured internal Recommendation API key."""
    try:
        expected = Settings().api_key.get_secret_value()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"status": "not_configured", "code": "api_key_unconfigured"},
        ) from exc
    if x_api_key is None or not hmac.compare_digest(x_api_key, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "invalid_api_key"},
            headers={"WWW-Authenticate": "ApiKey"},
        )


def unavailable(code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={"status": "not_configured", "code": code, "message": message},
    )
