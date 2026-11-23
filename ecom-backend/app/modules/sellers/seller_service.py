from datetime import datetime, timezone
from uuid import UUID
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.errors import conflict, not_found
from app.modules.access.models import Role, UserRole
from app.modules.sellers.seller_models import SellerApplication, Shop, ShopMember, ShopConversation, ShopMessage
from app.modules.sellers.seller_schemas import (
    SellerApplicationCreate, ConversationRead, MessageRead, ShopPage, ShopRead,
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
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise conflict("Duplicate shop or concurrent application approval") from exc
    db.refresh(shop)
    return shop
