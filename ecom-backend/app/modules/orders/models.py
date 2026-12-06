from datetime import datetime
from decimal import Decimal
from uuid import UUID
from sqlalchemy import DateTime, ForeignKey, Index, Integer, JSON, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base, IdMixin, TimestampMixin


class Order(Base, IdMixin, TimestampMixin):
    __tablename__ = "orders"
    __table_args__ = (Index("uq_orders_user_checkout_key", "user_id", "idempotency_key", unique=True),)
    # Nullable for orders created before checkout idempotency was introduced.
    idempotency_key: Mapped[UUID | None] = mapped_column(nullable=True)
    checkout_request_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    shipping_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), server_default="0")
    shipping_policy: Mapped[str] = mapped_column(String(30), default="FREE_SHIPPING", server_default="FREE_SHIPPING")
    order_number: Mapped[str] = mapped_column(String(40), unique=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(30), default="PENDING")
    total_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    shipping_address_snapshot: Mapped[dict] = mapped_column(JSON)


class ShopOrder(Base, IdMixin, TimestampMixin):
    __tablename__ = "shop_orders"
    __table_args__ = (UniqueConstraint("order_id", "shop_id"),)
    order_id: Mapped[UUID] = mapped_column(ForeignKey("orders.id"), index=True)
    shop_id: Mapped[UUID] = mapped_column(ForeignKey("shops.id"), index=True)
    status: Mapped[str] = mapped_column(String(30), default="PENDING")
    subtotal_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))


class OrderItem(Base, IdMixin):
    __tablename__ = "order_items"
    shop_order_id: Mapped[UUID] = mapped_column(ForeignKey("shop_orders.id"), index=True)
    product_id: Mapped[UUID] = mapped_column(ForeignKey("products.id"))
    variant_id: Mapped[UUID] = mapped_column(ForeignKey("product_variants.id"))
    product_name: Mapped[str] = mapped_column(String(255))
    sku_snapshot: Mapped[str] = mapped_column(String(100))
    attributes_snapshot: Mapped[dict] = mapped_column(JSON)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    quantity: Mapped[int] = mapped_column(Integer)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))


class OrderStatusHistory(Base, IdMixin):
    __tablename__ = "order_status_histories"
    shop_order_id: Mapped[UUID] = mapped_column(ForeignKey("shop_orders.id"), index=True)
    changed_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    old_status: Mapped[str] = mapped_column(String(30))
    new_status: Mapped[str] = mapped_column(String(30))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
