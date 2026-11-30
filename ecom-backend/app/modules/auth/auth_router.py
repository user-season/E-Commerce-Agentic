from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import Response as FastAPIResponse

from app.api.deps import CurrentUser, DB
from app.core.config import get_settings
from app.modules.auth import auth_schemas, auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])

REFRESH_COOKIE = "refresh_token"
REFRESH_COOKIE_MAX_AGE = 7 * 24 * 60 * 60


def _cookie_secure() -> bool:
    settings = get_settings()
    return settings.AUTH_COOKIE_SECURE if settings.AUTH_COOKIE_SECURE is not None else settings.APP_ENV == "production"


def _require_allowed_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin not in get_settings().CORS_ORIGINS:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Origin not allowed")


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        REFRESH_COOKIE,
        token,
        max_age=REFRESH_COOKIE_MAX_AGE,
        httponly=True,
        secure=_cookie_secure(),
        samesite="lax",
        path="/",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        REFRESH_COOKIE,
        httponly=True,
        secure=_cookie_secure(),
        samesite="lax",
        path="/",
    )

@router.get("/providers", response_model=auth_schemas.AuthProvidersResponse)
def auth_providers():
    client_id = get_settings().GOOGLE_CLIENT_ID.strip()
    return auth_schemas.AuthProvidersResponse(
        google_enabled=bool(client_id),
        google_client_id=client_id or None,
    )


@router.post(
    "/register",
    response_model=auth_schemas.UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(payload: auth_schemas.RegisterRequest, db: DB):
    user = auth_service.register(db, payload)
    return auth_schemas.UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        avatar_url=user.avatar_url,
        status=user.status,
        roles=["CUSTOMER"],
    )


@router.post("/login", response_model=auth_schemas.TokenResponse)
def login(payload: auth_schemas.LoginRequest, db: DB, response: Response):
    token_response, refresh_token = auth_service.login(db, payload)
    _set_refresh_cookie(response, refresh_token)
    return token_response


@router.post("/google", response_model=auth_schemas.TokenResponse)
def google_login(payload: auth_schemas.GoogleLoginRequest, db: DB, response: Response):
    token_response, refresh_token = auth_service.login_with_google(db, payload.credential)
    _set_refresh_cookie(response, refresh_token)
    return token_response


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT, response_class=FastAPIResponse)
def change_password(
    payload: auth_schemas.ChangePasswordRequest,
    user: CurrentUser,
    db: DB,
    response: Response,
):
    auth_service.change_password(db, user, payload.current_password, payload.new_password)
    _clear_refresh_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post("/refresh", response_model=auth_schemas.TokenResponse)
def refresh(request: Request, response: Response, db: DB):
    _require_allowed_origin(request)
    refresh_token = request.cookies.get(REFRESH_COOKIE)
    try:
        token_response, next_refresh_token = auth_service.refresh_session(db, refresh_token or "")
    except HTTPException:
        _clear_refresh_cookie(response)
        raise
    _set_refresh_cookie(response, next_refresh_token)
    return token_response


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, response_class=FastAPIResponse)
def logout(request: Request, response: Response, db: DB):
    _require_allowed_origin(request)
    auth_service.revoke_refresh_session(db, request.cookies.get(REFRESH_COOKIE))
    _clear_refresh_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=auth_schemas.UserResponse)
def me(user: CurrentUser, db: DB):
    return auth_schemas.UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        avatar_url=user.avatar_url,
        status=user.status,
        roles=auth_service.get_user_roles(db, user.id),
    )


