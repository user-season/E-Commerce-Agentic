from fastapi import HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.security import create_access_token, hash_password, verify_password
from app.core.errors import conflict
from app.modules.access.models import Role, UserRole
from app.modules.auth import auth_repository
from app.modules.auth.auth_schemas import LoginRequest, RegisterRequest, TokenResponse
from app.modules.users.user_models import User


def register(db: Session, data: RegisterRequest) -> User:
    email = str(data.email).strip().lower()
    if auth_repository.get_by_email(db, email):
        raise conflict("Email already registered")
    if (data.password != data.confirm_password):
        raise HTTPException(status_code=400, detail="Passwords do not match")
    user = User(email=email, full_name=data.full_name.strip(), password_hash=hash_password(data.password))
    try:
        db.add(user)
        db.flush()
        role = db.query(Role).filter(Role.code == "CUSTOMER").one_or_none()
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
    user = auth_repository.get_by_email(db, str(data.email).lower())
    if user is None or user.status != "active" or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return TokenResponse(access_token=create_access_token(user.id))
