from datetime import datetime, timezone
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.errors import conflict, not_found
from app.modules.access.models import Role, UserRole
from app.modules.sellers.seller_models import SellerApplication, Shop, ShopMember
from app.modules.sellers.seller_schemas import SellerApplicationCreate
from app.modules.users.user_models import User
from app.modules.admin.service import audit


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
