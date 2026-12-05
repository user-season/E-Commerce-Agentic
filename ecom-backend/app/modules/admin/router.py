from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response
from sqlalchemy import func, select

from app.api.deps import DB, AdminUser
from app.core.errors import conflict, not_found
from app.modules.admin import (
    ai_analytics_schemas,
    ai_analytics_service,
    audit_service,
    detail_schemas,
    detail_service,
)
from app.modules.admin.schemas import AccountStatusUpdate, ShopStatusUpdate
from app.modules.admin.service import audit
from app.modules.admin.system_health import SystemHealth, get_system_health
from app.modules.catalog.models import Product
from app.modules.orders.models import Order
from app.modules.sellers.seller_models import Shop
from app.modules.users.user_models import User

router = APIRouter(prefix="/admin", tags=["Administration"])


@router.get("/system/health", response_model=SystemHealth)
def system_health(admin: AdminUser):
    del admin
    return get_system_health()


@router.get("/dashboard")
def dashboard(db: DB, admin: AdminUser):
    del admin
    ai_summary = ai_analytics_service.get_dashboard_ai_summary(db)
    return {
        "users": db.scalar(select(func.count()).select_from(User)),
        "shops": db.scalar(select(func.count()).select_from(Shop)),
        "products": db.scalar(select(func.count()).select_from(Product)),
        "orders": db.scalar(select(func.count()).select_from(Order)),
        "pending_products": db.scalar(select(func.count()).select_from(Product).where(Product.status == "pending")),
        **ai_summary,
    }


@router.get("/orders")
def list_orders(
    db: DB,
    admin: AdminUser,
    page: int = 1,
    page_size: int = 30,
    status: str | None = None,
    search: str | None = None,
):
    from fastapi import HTTPException

    from app.modules.users.user_models import User

    if page < 1 or not 1 <= page_size <= 100:
        raise HTTPException(status_code=422, detail="Invalid pagination")
    filters = []
    if status and status.strip():
        filters.append(func.upper(Order.status) == status.strip().upper())
    if search and search.strip():
        filters.append(Order.order_number.ilike(f"%{search.strip()}%"))
    total_stmt = select(func.count()).select_from(Order)
    rows_stmt = (
        select(Order, User.email)
        .join(User, User.id == Order.user_id)
        .order_by(Order.created_at.desc(), Order.id.desc())
    )
    if filters:
        total_stmt = total_stmt.where(*filters)
        rows_stmt = rows_stmt.where(*filters)
    total = db.scalar(total_stmt) or 0
    rows = db.execute(rows_stmt.offset((page - 1) * page_size).limit(page_size)).all()
    return {
        "items": [
            {
                "id": str(order.id),
                "order_number": order.order_number,
                "customer_email": email,
                "status": order.status,
                "total_amount": order.total_amount,
                "created_at": order.created_at,
            }
            for order, email in rows
        ],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


@router.get("/users")
def list_users(db: DB, admin: AdminUser, page: int = 1, page_size: int = 30):
    from fastapi import HTTPException
    if page < 1 or not 1 <= page_size <= 100:
        raise HTTPException(status_code=422, detail="Invalid pagination")
    rows = db.scalars(select(User).order_by(User.created_at.desc())
                      .offset((page - 1) * page_size).limit(page_size)).all()
    # Intentionally exclude password hashes and security-related fields.
    return [{"id": str(user.id), "email": user.email, "full_name": user.full_name,
             "status": user.status} for user in rows]


@router.patch("/users/{user_id}/status")
def update_user_status(user_id: UUID, payload: AccountStatusUpdate, db: DB, admin: AdminUser):
    if user_id == admin.id and payload.status != "active":
        raise conflict("You cannot suspend your own account")
    user = db.get(User, user_id)
    if not user:
        raise not_found("User")
    before = user.status
    user.status = payload.status
    audit(db, admin, "user.status_changed", "user", user.id,
          {"before": before, "after": user.status, "reason": payload.reason})
    db.commit()
    return {"user_id": str(user.id), "status": user.status}


@router.get("/shops")
def list_all_shops(
    db: DB,
    admin: AdminUser,
    page: int = 1,
    page_size: int = 30,
    status: str | None = None,
    search: str | None = None,
):
    from fastapi import HTTPException
    from sqlalchemy import or_

    if page < 1 or not 1 <= page_size <= 100:
        raise HTTPException(status_code=422, detail="Invalid pagination")
    stmt = select(Shop).order_by(Shop.created_at.desc())
    if status and status.strip():
        stmt = stmt.where(func.lower(Shop.status) == status.strip().lower())
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(or_(Shop.name.ilike(pattern), Shop.slug.ilike(pattern)))
    shops = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    return [{"id": str(shop.id), "name": shop.name, "slug": shop.slug,
             "status": shop.status, "owner_id": str(shop.owner_id)} for shop in shops]


@router.patch("/shops/{shop_id}/status")
def update_shop_status(shop_id: UUID, payload: ShopStatusUpdate, db: DB, admin: AdminUser):
    shop = db.get(Shop, shop_id)
    if not shop:
        raise not_found("Shop")
    before = shop.status
    shop.status = payload.status
    audit(db, admin, "shop.status_changed", "shop", shop.id,
          {"before": before, "after": shop.status, "reason": payload.reason})
    db.commit()
    return {"shop_id": str(shop.id), "status": shop.status}


@router.get("/users/{user_id}", response_model=detail_schemas.UserDetail)
def user_detail(user_id: UUID, db: DB, admin: AdminUser):
    return detail_service.user_detail(db, user_id)


@router.get("/shops/{shop_id}", response_model=detail_schemas.ShopDetail)
def shop_detail(shop_id: UUID, db: DB, admin: AdminUser):
    return detail_service.shop_detail(db, shop_id)


@router.get("/products/{product_id}", response_model=detail_schemas.ProductAdminDetail)
def product_detail(product_id: UUID, db: DB, admin: AdminUser):
    return detail_service.product_detail(db, product_id)


@router.get("/seller-applications/{application_id}", response_model=detail_schemas.SellerApplicationDetail)
def seller_application_detail(application_id: UUID, db: DB, admin: AdminUser):
    return detail_service.seller_application_detail(db, application_id)


@router.get("/ai/overview", response_model=ai_analytics_schemas.AdminAiOverview)
def ai_analytics_overview(
    db: DB,
    admin: AdminUser,
    days: Annotated[int, Query()] = 7,
    mode: Annotated[ai_analytics_schemas.AiModeFilter, Query()] = "all",
) -> ai_analytics_schemas.AdminAiOverview:
    del admin
    return ai_analytics_service.get_ai_overview(db, days=days, mode=mode)


@router.get("/ai/turns", response_model=ai_analytics_schemas.AdminAiTurnPage)
def ai_analytics_turns(
    db: DB,
    admin: AdminUser,
    page: int = 1,
    page_size: int = 30,
    mode: Annotated[ai_analytics_schemas.AiModeFilter, Query()] = "all",
    status: Annotated[ai_analytics_schemas.AiStatusFilter, Query()] = "all",
    error_type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> ai_analytics_schemas.AdminAiTurnPage:
    del admin
    return ai_analytics_service.list_ai_turns(
        db,
        page=page,
        page_size=page_size,
        mode=mode,
        status=status,
        error_type=error_type,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/audit-logs", response_model=ai_analytics_schemas.AuditLogPage)
def audit_logs(
    db: DB,
    admin: AdminUser,
    page: int = 1,
    page_size: int = 30,
    action: str | None = None,
    entity_type: str | None = None,
    actor_search: str | None = None,
    entity_id: UUID | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> ai_analytics_schemas.AuditLogPage:
    del admin
    return audit_service.list_audit_logs(
        db,
        page=page,
        page_size=page_size,
        action=action,
        entity_type=entity_type,
        actor_search=actor_search,
        entity_id=entity_id,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/audit-logs/export")
def export_audit_logs(
    db: DB,
    admin: AdminUser,
    action: str | None = None,
    entity_type: str | None = None,
    actor_search: str | None = None,
    entity_id: UUID | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> Response:
    csv_body = audit_service.export_audit_logs_csv(
        db,
        admin,
        action=action,
        entity_type=entity_type,
        actor_search=actor_search,
        entity_id=entity_id,
        date_from=date_from,
        date_to=date_to,
    )
    return Response(
        content=csv_body.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="audit-logs.csv"'},
    )
