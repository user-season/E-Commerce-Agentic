from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import forbidden
from app.core.security import decode_access_token
from app.db.session import get_db
from app.modules.access.models import Role, UserRole
from app.modules.sellers.seller_models import Shop, ShopMember
from app.modules.users.user_models import User

DB = Annotated[Session, Depends(get_db)]
_bearer = HTTPBearer(auto_error=False)


def current_user(
    db: DB,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        user_id = decode_access_token(credentials.credentials)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    user = db.get(User, user_id)
    if user is None or user.status != "active":
        raise HTTPException(status_code=401, detail="Inactive or missing user")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_admin(db: DB, user: CurrentUser) -> User:
    found = (
        db.query(UserRole)
        .join(Role, Role.id == UserRole.role_id)
        .filter(UserRole.user_id == user.id, Role.code == "ADMIN")
        .first()
    )
    if not found:
        raise forbidden()
    return user


AdminUser = Annotated[User, Depends(require_admin)]


def ensure_shop_access(db: Session, user: User, shop_id: UUID, owner_only: bool = False) -> Shop:
    shop = db.get(Shop, shop_id)
    if not shop:
        raise HTTPException(status_code=404, detail="Shop not found")
    if shop.owner_id == user.id:
        return shop
    if not owner_only:
        member = (
            db.query(ShopMember)
            .filter_by(shop_id=shop_id, user_id=user.id, status="active")
            .first()
        )
        if member:
            return shop
    raise forbidden()
