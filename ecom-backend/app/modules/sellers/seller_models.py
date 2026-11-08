from datetime import datetime
from uuid import UUID
from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base, IdMixin, TimestampMixin


class Shop(Base, IdMixin, TimestampMixin):
    __tablename__ = "shops"
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(220), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    logo_url: Mapped[str | None] = mapped_column(Text)
    banner_url: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="active", nullable=False)
    is_on_vacation: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class ShopMember(Base, IdMixin, TimestampMixin):
    __tablename__ = "shop_members"
    __table_args__ = (UniqueConstraint("shop_id", "user_id"),)
    shop_id: Mapped[UUID] = mapped_column(ForeignKey("shops.id"), index=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[str] = mapped_column(String(30), default="STAFF", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)


class ShopConversation(Base, IdMixin, TimestampMixin):
    __tablename__ = "shop_conversations"
    __table_args__ = (UniqueConstraint("shop_id", "customer_id"),)
    shop_id: Mapped[UUID] = mapped_column(ForeignKey("shops.id"), index=True)
    customer_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)


class ShopMessage(Base, IdMixin):
    __tablename__ = "shop_messages"
    conversation_id: Mapped[UUID] = mapped_column(ForeignKey("shop_conversations.id", ondelete="CASCADE"), index=True)
    sender_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class SellerApplication(Base, IdMixin, TimestampMixin):
    __tablename__ = "seller_applications"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'approved', 'rejected')", name="ck_seller_applications_status"),
        CheckConstraint("business_type IN ('individual', 'company')", name="ck_seller_applications_business_type"),
    )
    applicant_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    shop_name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(220), nullable=False)
    business_type: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    reviewed_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
