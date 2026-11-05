from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DB
from app.modules.auth import auth_schemas, auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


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
        status=user.status,
        roles=["CUSTOMER"],
    )


@router.post("/login", response_model=auth_schemas.TokenResponse)
def login(payload: auth_schemas.LoginRequest, db: DB):
    return auth_service.login(db, payload)


@router.get("/me", response_model=auth_schemas.UserResponse)
def me(user: CurrentUser, db: DB):
    return auth_schemas.UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        status=user.status,
        roles=auth_service.get_user_roles(db, user.id),
    )


