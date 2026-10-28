from uuid import UUID
from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base, IdMixin, TimestampMixin


class Shipment(Base, IdMixin, TimestampMixin):
    __tablename__ = "shipments"
    shop_order_id: Mapped[UUID] = mapped_column(ForeignKey("shop_orders.id"), index=True)
    tracking_number: Mapped[str | None] = mapped_column(String(100))
    carrier: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(30), default="PENDING")
