from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import conflict
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.modules.auth.auth_models import RefreshSession
from app.modules.access.models import Role, UserRole
from app.modules.auth import auth_repository
from app.modules.auth.auth_schemas import LoginRequest, RegisterRequest, TokenResponse
from app.modules.sellers.seller_models import Shop, ShopMember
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


def login(db: Session, data: LoginRequest) -> tuple[TokenResponse, str]:
    user = auth_repository.get_by_email(db, str(data.email))
    if user is None or user.status != "active" or not verify_password(data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    refresh_token = create_refresh_token()
    now = datetime.now(timezone.utc)
    db.add(
        RefreshSession(
            user_id=user.id,
            token_hash=hash_refresh_token(refresh_token),
            expires_at=now + timedelta(days=7),
        )
    )
    db.commit()
    return TokenResponse(access_token=create_access_token(user.id)), refresh_token


def change_password(db: Session, user: User, current_password: str, new_password: str) -> None:
    if not verify_password(current_password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")

    now = datetime.now(timezone.utc)
    db.query(RefreshSession).filter(
        RefreshSession.user_id == user.id,
        RefreshSession.revoked_at.is_(None),
    ).update({RefreshSession.revoked_at: now}, synchronize_session=False)
    user.password_hash = hash_password(new_password)
    db.commit()


def refresh_session(db: Session, token: str) -> tuple[TokenResponse, str]:
    session = db.scalar(
        select(RefreshSession)
        .where(RefreshSession.token_hash == hash_refresh_token(token))
        .with_for_update()
    )
    now = datetime.now(timezone.utc)
    if session is None or session.revoked_at is not None or _as_utc(session.expires_at) <= now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh session")
    user = db.get(User, session.user_id)
    if user is None or user.status != "active":
        session.revoked_at = now
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh session")

    next_token = create_refresh_token()
    session.revoked_at = now
    db.add(
        RefreshSession(
            user_id=user.id,
            token_hash=hash_refresh_token(next_token),
            expires_at=session.expires_at,
        )
    )
    db.commit()
    return TokenResponse(access_token=create_access_token(user.id)), next_token


def revoke_refresh_session(db: Session, token: str | None) -> None:
    if not token:
        return
    session = db.scalar(
        select(RefreshSession)
        .where(RefreshSession.token_hash == hash_refresh_token(token))
        .with_for_update()
    )
    if session is not None and session.revoked_at is None:
        session.revoked_at = datetime.now(timezone.utc)
        db.commit()


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def get_user_roles(db: Session, user_id: UUID) -> list[str]:
    role_codes = list(auth_repository.get_role_codes(db, user_id))
    if "SELLER" not in role_codes:
        has_shop_access = (
            db.scalar(select(Shop.id).where(Shop.owner_id == user_id).limit(1)) is not None
            or db.scalar(
                select(ShopMember.id)
                .where(ShopMember.user_id == user_id, ShopMember.status == "active")
                .limit(1)
            )
            is not None
        )
        if has_shop_access:
            role_codes.append("SELLER")
    return role_codes or ["CUSTOMER"]
