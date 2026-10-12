from collections.abc import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt import InvalidTokenError

from .db import transaction
from .security import decode_access_token


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


def _load_user(token: str | None, required: bool) -> dict | None:
    if not token:
        if required:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
        return None

    try:
        payload = decode_access_token(token)
    except InvalidTokenError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token") from exc

    with transaction() as cursor:
        cursor.execute(
            """
            SELECT id, public_id, email, phone, full_name, role, status, email_verified, created_at
            FROM users WHERE public_id = %s
            """,
            (payload["sub"],),
        )
        user = cursor.fetchone()

    if not user or user["status"] != "active":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account is not active")
    return dict(user)


def get_current_user(token: str | None = Depends(oauth2_scheme)) -> dict:
    return _load_user(token, required=True)


def get_optional_user(token: str | None = Depends(oauth2_scheme)) -> dict | None:
    return _load_user(token, required=False)


def require_roles(*roles: str) -> Callable:
    def dependency(user: dict = Depends(get_current_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return user

    return dependency
