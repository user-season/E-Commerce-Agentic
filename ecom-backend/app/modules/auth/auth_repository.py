from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.access.models import Role, UserRole
from app.modules.users.user_models import User


def get_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def get_customer_role(db: Session) -> Role | None:
    return db.scalar(select(Role).where(Role.code == "CUSTOMER"))


def get_role_codes(db: Session, user_id: UUID) -> list[str]:
    statement = (
        select(Role.code)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id)
    )
    return list(db.scalars(statement).all())
