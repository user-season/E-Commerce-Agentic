from uuid import UUID
from fastapi import APIRouter, Query
from sqlalchemy import func, select
from app.api.deps import DB, CurrentUser
from app.core.errors import conflict, not_found
from app.modules.catalog.models import Category, Product, ProductVariant
from app.modules.orders.models import Order, OrderItem, ShopOrder
from app.modules.reviews.models import ProductReview
from app.modules.sellers.seller_models import Shop
from app.modules.reviews.schemas import (
    PublicReviewSummaryPage,
    ReviewCandidatePage,
    ReviewCreate,
    ReviewRead,
)

router = APIRouter(prefix="/reviews", tags=["Reviews"])


@router.get("/me", response_model=list[ReviewRead])
def my_reviews(db: DB, user: CurrentUser):
    # Include hidden reviews for their author so moderated items cannot be reviewed twice.
    return db.scalars(select(ProductReview).where(ProductReview.user_id == user.id)
                      .order_by(ProductReview.created_at.desc(), ProductReview.id)).all()


@router.get("/candidates", response_model=ReviewCandidatePage)
def review_candidates(
    db: DB,
    user: CurrentUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
):
    candidate_query = (
        select(
            OrderItem.id.label("id"),
            OrderItem.product_id.label("product_id"),
            OrderItem.product_name.label("product_name"),
            OrderItem.sku_snapshot.label("sku"),
            Order.order_number.label("order_number"),
            Shop.name.label("shop_name"),
        )
        .join(ShopOrder, ShopOrder.id == OrderItem.shop_order_id)
        .join(Order, Order.id == ShopOrder.order_id)
        .join(Shop, Shop.id == ShopOrder.shop_id)
        .where(
            Order.user_id == user.id,
            ShopOrder.status == "DELIVERED",
            ~select(ProductReview.id).where(ProductReview.order_item_id == OrderItem.id).exists(),
        )
    )
    total = db.scalar(select(func.count()).select_from(candidate_query.subquery())) or 0
    rows = db.execute(
        candidate_query.order_by(Order.created_at.desc(), Order.id, OrderItem.id)
        .offset((page - 1) * page_size).limit(page_size)
    ).mappings().all()
    return ReviewCandidatePage(
        items=[dict(row) for row in rows], page=page, page_size=page_size, total=total,
        total_pages=(total + page_size - 1) // page_size,
    )


def _public_review_summary(db: DB, product_id: UUID, page: int, page_size: int):
    is_public = db.scalar(
        select(Product.id)
        .join(Category, Category.id == Product.category_id)
        .join(Shop, Shop.id == Product.shop_id)
        .where(
            Product.id == product_id,
            Product.status == "approved",
            Category.is_active.is_(True),
            Shop.status == "active",
            Shop.is_on_vacation.is_(False),
            select(ProductVariant.id)
            .where(
                ProductVariant.product_id == Product.id,
                ProductVariant.is_active.is_(True),
            )
            .exists(),
        )
    )
    if not is_public:
        raise not_found("Product")
    conditions = (ProductReview.product_id == product_id, ProductReview.status == "visible")
    average_rating, review_count = db.execute(
        select(
            func.coalesce(func.avg(ProductReview.rating), 0),
            func.count(ProductReview.id),
        ).where(*conditions)
    ).one()
    items = db.scalars(
        select(ProductReview)
        .where(*conditions)
        .order_by(ProductReview.created_at.desc(), ProductReview.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    total = int(review_count)
    return {
        "average_rating": float(average_rating),
        "review_count": total,
        "items": [
            {"rating": item.rating, "comment": item.comment, "created_at": item.created_at.isoformat()}
            for item in items
        ],
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": (total + page_size - 1) // page_size,
    }


@router.get("/product/{product_id}", response_model=PublicReviewSummaryPage)
def public_reviews(
    product_id: UUID,
    db: DB,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
):
    return _public_review_summary(db, product_id, page, page_size)


@router.get("/product/{product_id}/summary", response_model=PublicReviewSummaryPage)
def public_review_summary(
    product_id: UUID,
    db: DB,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=5, ge=1, le=100),
):
    return _public_review_summary(db, product_id, page, page_size)


@router.post("", response_model=ReviewRead, status_code=201)
def write_review(payload: ReviewCreate, db: DB, user: CurrentUser):
    item = db.get(OrderItem, payload.order_item_id)
    if not item:
        raise not_found("Order item")
    part = db.get(ShopOrder, item.shop_order_id)
    order = db.get(Order, part.order_id)
    if order.user_id != user.id or part.status != "DELIVERED":
        raise conflict("Review only your delivered purchases")
    if db.scalar(select(ProductReview).where(ProductReview.order_item_id == item.id)):
        raise conflict("Item already reviewed")
    review = ProductReview(user_id=user.id, product_id=item.product_id, order_item_id=item.id,
                           rating=payload.rating, comment=payload.comment)
    db.add(review)
    db.commit()
    db.refresh(review)
    return review
