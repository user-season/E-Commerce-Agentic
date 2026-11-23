from uuid import UUID
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm import Session
from app.modules.orders.models import Order, ShopOrder, OrderItem


def shop_orders(db: Session, order_id: UUID):
    return db.scalars(select(ShopOrder).where(ShopOrder.order_id == order_id)).all()


def order_lines(db: Session, shop_order_id: UUID):
    return db.scalars(select(OrderItem).where(OrderItem.shop_order_id == shop_order_id)).all()


def shop_orders_for_orders(db: Session, order_ids: list[UUID]):
    if not order_ids:
        return []
    return db.scalars(
        select(ShopOrder).where(ShopOrder.order_id.in_(order_ids)).order_by(ShopOrder.id)
    ).all()


def order_lines_for_shop_orders(db: Session, shop_order_ids: list[UUID]):
    if not shop_order_ids:
        return []
    return db.scalars(
        select(OrderItem).where(OrderItem.shop_order_id.in_(shop_order_ids)).order_by(OrderItem.id)
    ).all()
