from uuid import UUID
from sqlalchemy import CheckConstraint, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base, IdMixin, TimestampMixin


class Cart(Base, IdMixin, TimestampMixin):
    __tablename__ = "carts"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), unique=True, index=True)


class CartItem(Base, IdMixin):
    __tablename__ = "cart_items"
    __table_args__ = (UniqueConstraint("cart_id", "variant_id"), CheckConstraint("quantity > 0", name="quantity_positive"))
    cart_id: Mapped[UUID] = mapped_column(ForeignKey("carts.id"), index=True)
    variant_id: Mapped[UUID] = mapped_column(ForeignKey("product_variants.id"), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
