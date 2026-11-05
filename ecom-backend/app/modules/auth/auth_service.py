from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import conflict
from app.core.security import create_access_token, hash_password, verify_password
from app.modules.access.models import Role, UserRole
from app.modules.auth import auth_repository
from app.modules.auth.auth_schemas import LoginRequest, RegisterRequest, TokenResponse
from app.modules.users.user_models import User


def register(db: Session, data: RegisterRequest) -> User:
    email = str(data.email).strip().lower()
    if data.confirm_password is not None and data.password != data.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match",
        )
    if auth_repository.get_by_email(db, email):
        raise conflict("Email already registered")

    user = User(
        email=email,
        full_name=data.full_name,
        password_hash=hash_password(data.password),
    )
    try:
        db.add(user)
        db.flush()
        role = auth_repository.get_customer_role(db)
        if role is None:
            role = Role(code="CUSTOMER", name="Customer")
            db.add(role)
            db.flush()
        db.add(UserRole(user_id=user.id, role_id=role.id))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise conflict("User registration conflict") from exc

    db.refresh(user)
    return user


def login(db: Session, data: LoginRequest) -> TokenResponse:
    user = auth_repository.get_by_email(db, str(data.email))
    if user is None or user.status != "active" or not verify_password(data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return TokenResponse(access_token=create_access_token(user.id))


def get_user_roles(db: Session, user_id: UUID) -> list[str]:
    role_codes = auth_repository.get_role_codes(db, user_id)
    return role_codes or ["CUSTOMER"]
