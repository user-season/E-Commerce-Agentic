import json
from decimal import Decimal
from uuid import UUID
from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select
from app.api.deps import DB, CurrentUser, AdminUser, ensure_shop_access
from app.core.errors import conflict, not_found
from app.modules.sellers import seller_schemas, seller_service
from app.modules.sellers.seller_models import Shop, ShopMember, SellerApplication
from app.modules.users.user_models import User

router = APIRouter(tags=["Sellers"])


@router.post("/seller-applications", response_model=seller_schemas.SellerApplicationRead, status_code=201)
def apply(payload: seller_schemas.SellerApplicationCreate, db: DB, user: CurrentUser):
    return seller_service.apply(db, user, payload)


@router.get("/seller-applications/me", response_model=list[seller_schemas.SellerApplicationRead])
def my_applications(db: DB, user: CurrentUser):
    return db.scalars(select(SellerApplication).where(SellerApplication.applicant_id == user.id)).all()


@router.get("/shops", response_model=list[seller_schemas.ShopRead])
def list_shops(
    db: DB, limit: int = 30, offset: int = 0,
    search: str | None = Query(default=None, max_length=200),
):
    return seller_service.list_public_shops(
        db, search=search, limit=min(max(1, limit), 100), offset=max(0, offset),
    )


@router.get("/shops/search", response_model=seller_schemas.ShopPage)
def search_shops(
    db: DB, search: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1), page_size: int = Query(default=20, ge=1, le=100),
    product_search: str | None = Query(default=None, max_length=100),
    category_id: UUID | None = None,
    brand: str | None = Query(default=None, min_length=1, max_length=100),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    min_rating: Decimal | None = Query(default=None, ge=0, le=5),
    min_sold: int | None = Query(default=None, ge=0),
    in_stock: bool | None = None,
    attributes: str | None = Query(default=None, max_length=1000),
):
    parsed_attributes = None
    if attributes is not None:
        try:
            parsed_attributes = json.loads(attributes)
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=422, detail="attributes must be a JSON object") from exc
        if (
            not isinstance(parsed_attributes, dict)
            or len(parsed_attributes) > 8
            or any(
                not isinstance(key, str) or not key.strip() or len(key) > 40
                or not isinstance(value, str) or len(value) > 80
                for key, value in parsed_attributes.items()
            )
        ):
            raise HTTPException(status_code=422, detail="attributes must be a bounded string object")
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(status_code=422, detail="min_price must be less than or equal to max_price")
    return seller_service.search_public_shops(
        db, search=search, page=page, page_size=page_size,
        product_search=product_search, category_id=category_id, brand=brand,
        min_price=min_price, max_price=max_price, min_rating=min_rating,
        min_sold=min_sold, in_stock=in_stock, attributes=parsed_attributes,
    )


@router.get("/shops/{shop_id}", response_model=seller_schemas.ShopRead)
def shop_detail(shop_id: UUID, db: DB):
    shop = db.get(Shop, shop_id)
    if not shop or shop.status != "active":
        raise not_found("Shop")
    return shop


@router.get("/messages/conversations", response_model=list[seller_schemas.ConversationRead])
def customer_conversations(db: DB, user: CurrentUser, limit: int = Query(default=20, ge=1, le=20), offset: int = Query(default=0, ge=0)):
    return seller_service.list_customer_conversations(db, user, limit=limit, offset=offset)


@router.post("/shops/{shop_id}/messages/conversations", response_model=seller_schemas.ConversationRead)
def create_customer_conversation(shop_id: UUID, db: DB, user: CurrentUser):
    return seller_service.get_or_create_customer_conversation(db, user, shop_id)


@router.get("/seller/shops/{shop_id}/messages/conversations", response_model=list[seller_schemas.ConversationRead])
def seller_conversations(shop_id: UUID, db: DB, user: CurrentUser, limit: int = Query(default=20, ge=1, le=20), offset: int = Query(default=0, ge=0)):
    return seller_service.list_seller_conversations(db, user, shop_id, limit=limit, offset=offset)


@router.get("/messages/conversations/{conversation_id}/messages", response_model=list[seller_schemas.MessageRead])
def conversation_messages(
    conversation_id: UUID, db: DB, user: CurrentUser,
    before: UUID | None = None, limit: int = Query(default=50, ge=1, le=50),
):
    return seller_service.conversation_messages(db, user, conversation_id, before=before, limit=limit)


@router.post("/messages/conversations/{conversation_id}/messages", response_model=seller_schemas.MessageRead, status_code=201)
def send_conversation_message(conversation_id: UUID, payload: seller_schemas.MessageCreate, db: DB, user: CurrentUser):
    return seller_service.send_message(db, user, conversation_id, payload.body)


@router.get("/seller/shops", response_model=list[seller_schemas.ShopRead])
def my_shops(db: DB, user: CurrentUser):
    return seller_service.list_accessible_shops(db, user)


@router.get("/seller/shops/{shop_id}/analytics", response_model=seller_schemas.SellerAnalyticsRead)
def seller_shop_analytics(
    shop_id: UUID,
    db: DB,
    user: CurrentUser,
    days: int = Query(default=30, ge=1, le=365),
    low_stock_threshold: int = Query(default=5, ge=0, le=1000),
):
    shop = ensure_shop_access(db, user, shop_id)
    return seller_service.get_shop_analytics(
        db, shop, days=days, low_stock_threshold=low_stock_threshold,
    )


@router.patch("/seller/shops/{shop_id}", response_model=seller_schemas.ShopRead)
def update_shop(shop_id: UUID, payload: seller_schemas.ShopUpdate, db: DB, user: CurrentUser):
    shop = ensure_shop_access(db, user, shop_id, owner_only=True)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(shop, key, value)
    db.commit()
    db.refresh(shop)
    return shop


@router.post("/seller/shops/{shop_id}/members", status_code=201)
def invite_member(shop_id: UUID, payload: seller_schemas.MemberInvite, db: DB, user: CurrentUser):
    ensure_shop_access(db, user, shop_id, owner_only=True)
    if db.get(User, payload.user_id) is None:
        raise not_found("User")
    if db.scalar(select(ShopMember).where(ShopMember.shop_id == shop_id, ShopMember.user_id == payload.user_id)):
        raise conflict("Member already exists")
    member = ShopMember(shop_id=shop_id, user_id=payload.user_id, role=payload.role)
    db.add(member)
    seller_service.ensure_seller_role(db, payload.user_id)
    db.commit()
    return {"id": str(member.id), "status": member.status}


@router.get("/admin/seller-applications", response_model=list[seller_schemas.SellerApplicationRead])
def pending_applications(db: DB, admin: AdminUser):
    return db.scalars(select(SellerApplication).where(SellerApplication.status == "pending")).all()


@router.post("/admin/seller-applications/{application_id}/approve", response_model=seller_schemas.ShopRead)
def approve_application(application_id: UUID, db: DB, admin: AdminUser):
    return seller_service.approve(db, admin, application_id)


@router.post("/admin/seller-applications/{application_id}/reject", response_model=seller_schemas.SellerApplicationRead)
def reject_application(application_id: UUID, payload: seller_schemas.RejectRequest, db: DB, admin: AdminUser):
    from datetime import datetime, timezone
    item = db.get(SellerApplication, application_id)
    if not item:
        raise not_found("Application")
    if item.status != "pending":
        raise conflict("Application has already been reviewed")
    item.status = "rejected"
    item.rejection_reason = payload.reason
    item.reviewed_by = admin.id
    item.reviewed_at = datetime.now(timezone.utc)
    from app.modules.notifications.service import notify_user
    notify_user(
        db,
        user_id=item.applicant_id,
        category="seller",
        title="Hồ sơ mở gian hàng chưa được duyệt",
        body=f"Hồ sơ gian hàng {item.shop_name} bị từ chối. Lý do: {payload.reason}",
        link_url="/seller/register",
    )
    db.commit()
    db.refresh(item)
    return item
