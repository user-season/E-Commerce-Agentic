from app.modules.users.user_models import User
from uuid import UUID
from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base, IdMixin, TimestampMixin
from sqlalchemy.orm import relationship

class AuthAccount(Base, IdMixin, TimestampMixin):
    __tablename__ = "auth_accounts"
    __table_args__ = (UniqueConstraint("provider", "provider_user_id"),)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    provider: Mapped[str] = mapped_column(String(30))
    provider_user_id: Mapped[str] = mapped_column(String(255))

    # RELATIONSHIPS
    user: Mapped["User"] = relationship(back_populates="accounts")
