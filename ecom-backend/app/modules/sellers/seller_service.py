from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.errors import conflict, not_found
from app.modules.access.models import Role, UserRole
from app.modules.catalog.models import Product, ProductVariant
from app.modules.inventory.models import Inventory
from app.modules.notifications.service import notify_user
from app.modules.orders.models import OrderItem, ShopOrder
from app.modules.reviews.models import ProductReview
from app.modules.sellers.seller_models import SellerApplication, Shop, ShopMember, ShopConversation, ShopMessage
from app.modules.sellers.seller_schemas import (
    SellerApplicationCreate,
    SellerAnalyticsRead,
    SellerDailyPointRead,
    TopSellingProductRead,
    LowRatedProductRead,
    ConversationRead,
    MessageRead,
    ShopPage,
    ShopRead,
)
from app.modules.users.user_models import User
from app.modules.catalog import repository as catalog_repository
from app.modules.admin.service import audit


def _public_shop_query(search: str | None = None):
    query = select(Shop).where(Shop.status == "active")
    term = (search or "").strip()
    if term:
        query = query.where(Shop.name.icontains(term, autoescape=True))
    return query


def list_public_shops(db: Session, *, search: str | None = None, limit: int = 30, offset: int = 0):
    return db.scalars(
        _public_shop_query(search)
        .order_by(Shop.created_at.desc(), Shop.id)
        .offset(offset).limit(limit)
    ).all()


def search_public_shops(
    db: Session, *, search: str | None = None, page: int = 1, page_size: int = 20,
    product_search: str | None = None, category_id: UUID | None = None,
    brand: str | None = None, min_price=None, max_price=None, min_rating=None,
    min_sold: int | None = None, in_stock: bool | None = None,
    attributes: dict[str, str] | None = None,
) -> ShopPage:
    query = _public_shop_query(search)
    product_filtered = any((
        product_search, category_id, brand, min_price is not None, max_price is not None,
        min_rating is not None, min_sold is not None, in_stock is not None, attributes,
    ))
    if product_filtered:
        shop_ids = catalog_repository.public_shop_ids(
            db, product_search=product_search, category_id=category_id, brand=brand,
            min_price=min_price, max_price=max_price, min_rating=min_rating,
            min_sold=min_sold, in_stock=in_stock, attributes=attributes,
        )
        query = query.where(Shop.id.in_(shop_ids))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    shops = db.scalars(
        query.order_by(Shop.created_at.desc(), Shop.id)
        .offset((page - 1) * page_size).limit(page_size)
    ).all()
    return ShopPage(
        items=[ShopRead.model_validate(shop) for shop in shops],
        page=page, page_size=page_size, total=total,
        total_pages=(total + page_size - 1) // page_size,
    )


def apply(db: Session, user: User, data: SellerApplicationCreate) -> SellerApplication:
    if db.scalar(select(Shop).where(Shop.slug == data.slug)):
        raise conflict("Shop slug unavailable")
    if db.scalar(select(SellerApplication).where(SellerApplication.applicant_id == user.id, SellerApplication.status == "pending")):
        raise conflict("A pending application already exists")
    record = SellerApplication(applicant_id=user.id, **data.model_dump())
    db.add(record)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise conflict("Seller application conflicts with an existing record") from exc
    db.refresh(record)
    return record


def _message_window(db: Session, conversation_id: UUID, *, before: UUID | None = None, limit: int = 50):
    query = select(ShopMessage).where(ShopMessage.conversation_id == conversation_id)
    if before is not None:
        cursor = db.get(ShopMessage, before)
        if cursor is None or cursor.conversation_id != conversation_id:
            raise not_found("Message")
        query = query.where(
            (ShopMessage.created_at < cursor.created_at)
            | ((ShopMessage.created_at == cursor.created_at) & (ShopMessage.id < cursor.id))
        )
    messages = db.scalars(query.order_by(ShopMessage.created_at.desc(), ShopMessage.id.desc()).limit(limit)).all()
    return [MessageRead(
        id=message.id, conversation_id=message.conversation_id, sender_id=message.sender_id,
        sender_name=(sender.full_name if (sender := db.get(User, message.sender_id)) else "Người dùng"),
        body=message.body, created_at=message.created_at,
    ) for message in reversed(messages)]


def conversation_messages(db: Session, user: User, conversation_id: UUID, *, before: UUID | None = None, limit: int = 50):
    conversation = db.get(ShopConversation, conversation_id)
    if conversation is None:
        raise not_found("Conversation")
    if user.id != conversation.customer_id:
        from app.api.deps import ensure_shop_access
        ensure_shop_access(db, user, conversation.shop_id)
    return _message_window(db, conversation_id, before=before, limit=min(max(1, limit), 50))


def _conversation_read(db: Session, conversation: ShopConversation) -> ConversationRead:
    shop = db.get(Shop, conversation.shop_id)
    customer = db.get(User, conversation.customer_id)
    return ConversationRead(
        id=conversation.id,
        shop_id=conversation.shop_id,
        shop_name=shop.name if shop else "Cửa hàng",
        customer_id=conversation.customer_id,
        customer_name=customer.full_name if customer else "Khách hàng",
        customer_email=customer.email if customer else "",
        messages=_message_window(db, conversation.id),
    )


def _inbox_query():
    """Exclude unopened/empty threads before applying inbox pagination."""
    has_messages = select(ShopMessage.id).where(
        ShopMessage.conversation_id == ShopConversation.id
    ).exists()
    return select(ShopConversation).where(has_messages)


def list_customer_conversations(db: Session, customer: User, *, limit: int = 20, offset: int = 0):
    conversations = db.scalars(
        _inbox_query()
        .where(ShopConversation.customer_id == customer.id)
        .order_by(ShopConversation.updated_at.desc(), ShopConversation.id)
        .limit(min(max(1, limit), 20)).offset(max(0, offset))
    ).all()
    return [_conversation_read(db, conversation) for conversation in conversations]


def list_seller_conversations(db: Session, seller: User, shop_id: UUID, *, limit: int = 20, offset: int = 0):
    from app.api.deps import ensure_shop_access
    ensure_shop_access(db, seller, shop_id)
    conversations = db.scalars(
        _inbox_query()
        .where(ShopConversation.shop_id == shop_id)
        .order_by(ShopConversation.updated_at.desc(), ShopConversation.id)
        .limit(min(max(1, limit), 20)).offset(max(0, offset))
    ).all()
    return [_conversation_read(db, conversation) for conversation in conversations]


def send_message(db: Session, sender: User, conversation_id: UUID, body: str):
    conversation = db.scalar(
        select(ShopConversation).where(ShopConversation.id == conversation_id).with_for_update()
    )
    if not conversation:
        raise not_found("Conversation")
    if sender.id != conversation.customer_id:
        from app.api.deps import ensure_shop_access
        ensure_shop_access(db, sender, conversation.shop_id)
    message = ShopMessage(conversation_id=conversation.id, sender_id=sender.id, body=body.strip())
    if not message.body:
        raise conflict("Message cannot be empty")
    db.add(message)
    conversation.updated_at = datetime.now(timezone.utc)
    if sender.id != conversation.customer_id:
        shop = db.get(Shop, conversation.shop_id)
        shop_name = shop.name if shop else "Gian hàng"
        notify_user(
            db,
            user_id=conversation.customer_id,
            category="message",
            title=f"Tin nhắn mới từ {shop_name}",
            body=message.body[:180],
            link_url=f"/account/messages?shopId={conversation.shop_id}",
        )
    db.commit()
    db.refresh(message)
    return MessageRead(
        id=message.id,
        conversation_id=message.conversation_id,
        sender_id=message.sender_id,
        sender_name=sender.full_name,
        body=message.body,
        created_at=message.created_at,
    )


def get_or_create_customer_conversation(db: Session, customer: User, shop_id: UUID):
    shop = db.get(Shop, shop_id)
    if not shop or shop.status != "active":
        raise not_found("Shop")
    conversation = db.scalar(select(ShopConversation).where(
        ShopConversation.shop_id == shop_id,
        ShopConversation.customer_id == customer.id,
    ))
    if conversation is None:
        conversation = ShopConversation(shop_id=shop_id, customer_id=customer.id)
        db.add(conversation)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            conversation = db.scalar(select(ShopConversation).where(
                ShopConversation.shop_id == shop_id,
                ShopConversation.customer_id == customer.id,
            ))
        if conversation is None:
            raise conflict("Could not create conversation")
    return _conversation_read(db, conversation)


def approve(db: Session, admin: User, application_id: UUID) -> Shop:
    application = db.scalar(select(SellerApplication).where(SellerApplication.id == application_id).with_for_update())
    if not application:
        raise not_found("Application")
    if application.status != "pending":
        raise conflict("Application has already been reviewed")
    if db.scalar(select(Shop.id).where(Shop.slug == application.slug)):
        raise conflict("Shop slug unavailable")
    shop = Shop(owner_id=application.applicant_id, name=application.shop_name, slug=application.slug)
    db.add(shop)
    db.flush()
    application.status = "approved"
    application.reviewed_by = admin.id
    application.reviewed_at = datetime.now(timezone.utc)
    audit(db, admin, "seller_application.approved", "seller_application", application.id, {"shop_id": str(shop.id)})
    role = db.scalar(select(Role).where(Role.code == "SELLER"))
    if role is None:
        role = Role(code="SELLER", name="Seller")
        db.add(role)
        db.flush()
    if db.get(UserRole, (application.applicant_id, role.id)) is None:
        db.add(UserRole(user_id=application.applicant_id, role_id=role.id))
    notify_user(
        db,
        user_id=application.applicant_id,
        category="seller",
        title="Hồ sơ mở gian hàng đã được phê duyệt",
        body=f"Gian hàng {shop.name} đã sẵn sàng hoạt động. Bạn có thể truy cập kênh người bán để đăng sản phẩm.",
        link_url="/seller/shop",
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise conflict("Duplicate shop or concurrent application approval") from exc
    db.refresh(shop)
    return shop


def ensure_seller_role(db: Session, user_id: UUID) -> None:
    role = db.scalar(select(Role).where(Role.code == "SELLER"))
    if role is None:
        role = Role(code="SELLER", name="Seller")
        db.add(role)
        db.flush()
    if db.get(UserRole, (user_id, role.id)) is None:
        db.add(UserRole(user_id=user_id, role_id=role.id))


def list_accessible_shops(db: Session, user: User) -> list[Shop]:
    member_shop_ids = select(ShopMember.shop_id).where(
        ShopMember.user_id == user.id,
        ShopMember.status == "active",
    )
    return list(
        db.scalars(
            select(Shop)
            .where(or_(Shop.owner_id == user.id, Shop.id.in_(member_shop_ids)))
            .order_by(Shop.created_at.asc(), Shop.id)
        ).all()
    )


def _utc_date_key(dt: datetime) -> str:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc).date().isoformat()
    return dt.astimezone(timezone.utc).date().isoformat()


def get_shop_analytics(
    db: Session,
    shop: Shop,
    *,
    days: int = 30,
    low_stock_threshold: int = 5,
) -> SellerAnalyticsRead:
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=days)
    prev_since = now - timedelta(days=days * 2)
    is_sqlite = db.bind is not None and db.bind.dialect.name == "sqlite"
    since_param = since.replace(tzinfo=None) if is_sqlite else since
    prev_since_param = prev_since.replace(tzinfo=None) if is_sqlite else prev_since

    current_orders = db.execute(
        select(
            ShopOrder.created_at,
            ShopOrder.status,
            ShopOrder.subtotal_amount,
        ).where(ShopOrder.shop_id == shop.id, ShopOrder.created_at >= since_param)
    ).all()

    orders_by_status: dict[str, int] = {
        "PENDING": 0,
        "CONFIRMED": 0,
        "PROCESSING": 0,
        "SHIPPED": 0,
        "DELIVERED": 0,
        "CANCELLED": 0,
    }
    revenue_delivered = Decimal("0.00")
    revenue_in_progress = Decimal("0.00")
    in_progress_statuses = {"PENDING", "CONFIRMED", "PROCESSING", "SHIPPED"}
    total_orders = 0

    day_keys = [
        (now.date() - timedelta(days=offset)).isoformat()
        for offset in range(days - 1, -1, -1)
    ]
    daily_buckets: dict[str, dict[str, Decimal | int]] = {
        key: {
            "revenue_delivered": Decimal("0.00"),
            "revenue_in_progress": Decimal("0.00"),
            "total_orders": 0,
            "delivered_orders": 0,
            "cancelled_orders": 0,
        }
        for key in day_keys
    }

    for created_at, status_name, amount_val in current_orders:
        amount_dec = Decimal(str(amount_val or 0))
        orders_by_status[status_name] = orders_by_status.get(status_name, 0) + 1
        total_orders += 1
        if status_name == "DELIVERED":
            revenue_delivered += amount_dec
        elif status_name in in_progress_statuses:
            revenue_in_progress += amount_dec

        if created_at is not None and day_keys:
            raw_key = _utc_date_key(created_at)
            if raw_key < day_keys[0]:
                target_key = day_keys[0]
            elif raw_key > day_keys[-1]:
                target_key = day_keys[-1]
            else:
                target_key = raw_key
            bucket = daily_buckets[target_key]
            bucket["total_orders"] = int(bucket["total_orders"]) + 1
            if status_name == "DELIVERED":
                bucket["revenue_delivered"] = Decimal(str(bucket["revenue_delivered"])) + amount_dec
                bucket["delivered_orders"] = int(bucket["delivered_orders"]) + 1
            elif status_name in in_progress_statuses:
                bucket["revenue_in_progress"] = Decimal(str(bucket["revenue_in_progress"])) + amount_dec
            elif status_name == "CANCELLED":
                bucket["cancelled_orders"] = int(bucket["cancelled_orders"]) + 1

    prev_order_rows = db.execute(
        select(
            ShopOrder.status,
            func.count(ShopOrder.id),
            func.coalesce(func.sum(ShopOrder.subtotal_amount), 0),
        )
        .where(
            ShopOrder.shop_id == shop.id,
            ShopOrder.created_at >= prev_since_param,
            ShopOrder.created_at < since_param,
        )
        .group_by(ShopOrder.status)
    ).all()

    previous_revenue_delivered = Decimal("0.00")
    previous_total_orders = 0
    for status_name, count_val, amount_val in prev_order_rows:
        previous_total_orders += int(count_val or 0)
        if status_name == "DELIVERED":
            previous_revenue_delivered += Decimal(str(amount_val or 0))

    revenue_growth_pct = (
        round(
            float(
                (revenue_delivered - previous_revenue_delivered)
                / previous_revenue_delivered
                * Decimal("100")
            ),
            1,
        )
        if previous_revenue_delivered > 0
        else None
    )
    orders_growth_pct = (
        round(((total_orders - previous_total_orders) / previous_total_orders) * 100.0, 1)
        if previous_total_orders > 0
        else None
    )
    delivered_count = orders_by_status["DELIVERED"]
    average_order_value = (
        (revenue_delivered / Decimal(delivered_count)).quantize(Decimal("0.01"))
        if delivered_count > 0
        else Decimal("0.00")
    )

    daily_series = [
        SellerDailyPointRead(
            date=key,
            revenue_delivered=Decimal(str(bucket["revenue_delivered"])),
            revenue_in_progress=Decimal(str(bucket["revenue_in_progress"])),
            total_orders=int(bucket["total_orders"]),
            delivered_orders=int(bucket["delivered_orders"]),
            cancelled_orders=int(bucket["cancelled_orders"]),
        )
        for key, bucket in daily_buckets.items()
    ]

    cancellation_rate = (
        round(orders_by_status["CANCELLED"] / total_orders, 4) if total_orders > 0 else 0.0
    )

    product_rows = db.execute(
        select(Product.status, func.count(Product.id))
        .where(Product.shop_id == shop.id)
        .group_by(Product.status)
    ).all()
    products_by_status: dict[str, int] = {
        "draft": 0,
        "pending": 0,
        "approved": 0,
        "rejected": 0,
    }
    for status_name, count_val in product_rows:
        products_by_status[status_name] = int(count_val or 0)

    available_expr = Inventory.quantity_on_hand - Inventory.quantity_reserved
    low_stock_variant_count = int(
        db.scalar(
            select(func.count(ProductVariant.id))
            .join(Product, Product.id == ProductVariant.product_id)
            .join(Inventory, Inventory.variant_id == ProductVariant.id)
            .where(
                Product.shop_id == shop.id,
                ProductVariant.is_active.is_(True),
                available_expr <= low_stock_threshold,
            )
        )
        or 0
    )

    avg_rating_raw, review_count_raw = db.execute(
        select(
            func.coalesce(func.avg(ProductReview.rating), 0),
            func.count(ProductReview.id),
        )
        .join(Product, Product.id == ProductReview.product_id)
        .where(Product.shop_id == shop.id, ProductReview.status == "visible")
    ).one()

    top_rows = db.execute(
        select(
            OrderItem.product_id,
            func.coalesce(Product.name, func.max(OrderItem.product_name)).label("product_name"),
            func.coalesce(func.sum(OrderItem.quantity), 0).label("units_sold"),
            func.coalesce(func.sum(OrderItem.total_amount), 0).label("revenue"),
        )
        .join(ShopOrder, ShopOrder.id == OrderItem.shop_order_id)
        .outerjoin(Product, Product.id == OrderItem.product_id)
        .where(
            ShopOrder.shop_id == shop.id,
            ShopOrder.status == "DELIVERED",
            ShopOrder.created_at >= since_param,
        )
        .group_by(OrderItem.product_id, Product.name)
        .order_by(func.sum(OrderItem.quantity).desc(), func.sum(OrderItem.total_amount).desc())
        .limit(5)
    ).all()
    top_products = [
        TopSellingProductRead(
            product_id=row.product_id,
            product_name=str(row.product_name),
            units_sold=int(row.units_sold or 0),
            revenue=Decimal(str(row.revenue or 0)),
        )
        for row in top_rows
    ]

    low_rated_rows = db.execute(
        select(
            Product.id.label("product_id"),
            Product.name.label("product_name"),
            func.avg(ProductReview.rating).label("average_rating"),
            func.count(ProductReview.id).label("review_count"),
        )
        .join(ProductReview, ProductReview.product_id == Product.id)
        .where(
            Product.shop_id == shop.id,
            Product.status == "approved",
            ProductReview.status == "visible",
        )
        .group_by(Product.id, Product.name)
        .order_by(func.avg(ProductReview.rating).asc(), func.count(ProductReview.id).desc())
        .limit(5)
    ).all()
    lowest_rated_products = [
        LowRatedProductRead(
            product_id=row.product_id,
            product_name=str(row.product_name),
            average_rating=round(float(row.average_rating or 0.0), 2),
            review_count=int(row.review_count or 0),
        )
        for row in low_rated_rows
    ]

    return SellerAnalyticsRead(
        shop_id=shop.id,
        shop_name=shop.name,
        status=shop.status,
        is_on_vacation=shop.is_on_vacation,
        period_days=days,
        revenue_delivered=revenue_delivered,
        revenue_in_progress=revenue_in_progress,
        previous_revenue_delivered=previous_revenue_delivered,
        revenue_growth_pct=revenue_growth_pct,
        total_orders=total_orders,
        previous_total_orders=previous_total_orders,
        orders_growth_pct=orders_growth_pct,
        average_order_value=average_order_value,
        orders_by_status=orders_by_status,
        cancellation_rate=cancellation_rate,
        products_by_status=products_by_status,
        low_stock_variant_count=low_stock_variant_count,
        average_rating=round(float(avg_rating_raw or 0.0), 2),
        review_count=int(review_count_raw or 0),
        top_products=top_products,
        lowest_rated_products=lowest_rated_products,
        daily_series=daily_series,
    )
