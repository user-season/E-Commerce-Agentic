from datetime import datetime, timedelta, timezone
import logging
import secrets
from uuid import UUID

import jwt
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import conflict
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.modules.auth.auth_models import AuthAccount, RefreshSession
from app.modules.access.models import Role, UserRole
from app.modules.auth import auth_repository
from app.modules.auth.auth_schemas import LoginRequest, RegisterRequest, TokenResponse
from app.modules.sellers.seller_models import Shop, ShopMember
from app.modules.users.user_models import User

GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ("accounts.google.com", "https://accounts.google.com")
_google_jwk_client = jwt.PyJWKClient(GOOGLE_JWKS_URL, cache_keys=True, lifespan=3600)
logger = logging.getLogger(__name__)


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


def _issue_session(db: Session, user: User) -> tuple[TokenResponse, str]:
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
    return TokenResponse(access_token=create_access_token(user.id, get_user_roles(db, user.id))), refresh_token


def login(db: Session, data: LoginRequest) -> tuple[TokenResponse, str]:
    user = auth_repository.get_by_email(db, str(data.email))
    if user is None or user.status != "active" or not verify_password(data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _issue_session(db, user)


def verify_google_id_token(credential: str, client_id: str) -> dict:
    try:
        signing_key = _google_jwk_client.get_signing_key_from_jwt(credential)
        claims = jwt.decode(
            credential,
            signing_key.key,
            algorithms=["RS256"],
            audience=client_id,
            leeway=60,
            options={"require": ["exp", "sub", "email"]},
        )
    except (jwt.PyJWTError, ValueError) as exc:
        logger.warning("Google ID token verification failed (%s): %s", type(exc).__name__, exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google credential",
        ) from exc

    if claims.get("iss") not in GOOGLE_ISSUERS or not claims.get("email_verified"):
        logger.warning(
            "Google ID token rejected: iss=%r email_verified=%r",
            claims.get("iss"),
            claims.get("email_verified"),
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unverified Google account",
        )
    return claims


def login_with_google(db: Session, credential: str) -> tuple[TokenResponse, str]:
    client_id = get_settings().GOOGLE_CLIENT_ID.strip()
    if not client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth is not configured on this server",
        )

    claims = verify_google_id_token(credential, client_id)
    provider_user_id = str(claims["sub"])
    email = str(claims["email"]).strip().lower()
    raw_name = str(claims.get("name") or "").strip()
    full_name = (raw_name if len(raw_name) >= 2 else email.split("@")[0])[:150]
    picture = claims.get("picture") if isinstance(claims.get("picture"), str) else None
    now = datetime.now(timezone.utc)

    account = db.scalar(
        select(AuthAccount).where(
            AuthAccount.provider == "google",
            AuthAccount.provider_user_id == provider_user_id,
        )
    )
    user = db.get(User, account.user_id) if account else None

    if user is None:
        user = auth_repository.get_by_email(db, email)
        if user is not None:
            if user.status != "active":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Account is not active",
                )
            if not user.email_verified_at:
                user.email_verified_at = now
            if picture and not user.avatar_url:
                user.avatar_url = picture
            db.add(AuthAccount(user_id=user.id, provider="google", provider_user_id=provider_user_id))
            db.flush()
        else:
            user = User(
                email=email,
                full_name=full_name,
                password_hash=hash_password(secrets.token_urlsafe(32)),
                avatar_url=picture,
                email_verified_at=now,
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
                db.add(AuthAccount(user_id=user.id, provider="google", provider_user_id=provider_user_id))
                db.flush()
            except IntegrityError as exc:
                db.rollback()
                raise conflict("Google sign-in conflict; please retry") from exc
    elif user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is not active",
        )

    return _issue_session(db, user)


def delete_account(
    db: Session,
    user: User,
    current_password: str | None,
    confirmation: str,
) -> None:
    if "ADMIN" in get_user_roles(db, user.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin accounts cannot be self-deleted",
        )

    normalized_confirm = confirmation.strip().lower()
    has_oauth = (
        db.scalar(select(AuthAccount.id).where(AuthAccount.user_id == user.id).limit(1))
        is not None
    )
    if current_password:
        if not verify_password(current_password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect",
            )
        if normalized_confirm not in {"delete", "xoa tai khoan", user.email.lower()}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid deletion confirmation",
            )
    else:
        if not has_oauth:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is required to delete account",
            )
        if normalized_confirm != user.email.lower():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please type your account email to confirm deletion",
            )

    now = datetime.now(timezone.utc)
    db.query(RefreshSession).filter(
        RefreshSession.user_id == user.id,
        RefreshSession.revoked_at.is_(None),
    ).update({RefreshSession.revoked_at: now}, synchronize_session=False)
    db.query(AuthAccount).filter(AuthAccount.user_id == user.id).delete(synchronize_session=False)
    user.status = "deleted"
    user.email = f"deleted+{user.id}@deleted.local"
    user.phone = None
    user.avatar_url = None
    user.full_name = "Deleted User"
    user.password_hash = hash_password(secrets.token_urlsafe(32))
    db.commit()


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
    return TokenResponse(access_token=create_access_token(user.id, get_user_roles(db, user.id))), next_token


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
