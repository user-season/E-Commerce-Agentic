from fastapi import APIRouter, status
from app.api.deps import DB, CurrentUser
from app.modules.access.models import Role, UserRole
from app.modules.auth import auth_schemas, auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])



@router.post("/register", response_model=auth_schemas.UserResponse, status_code=status.HTTP_201_CREATED)
def register(payload: auth_schemas.RegisterRequest, db: DB):
    print(payload)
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
    roles = (
        db.query(Role.code)
        .join(UserRole, UserRole.role_id == Role.id)
        .filter(UserRole.user_id == user.id)
        .all()
    )
    role_codes = [r[0] for r in roles]
    if not role_codes:
        role_codes = ["CUSTOMER"]
    return auth_schemas.UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        status=user.status,
        roles=role_codes,
    )


