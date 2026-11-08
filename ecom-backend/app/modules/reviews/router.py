from uuid import UUID
from fastapi import APIRouter
from sqlalchemy import select
from app.api.deps import DB, CurrentUser
from app.core.errors import conflict, not_found
from app.modules.orders.models import Order, OrderItem, ShopOrder
from app.modules.reviews.models import ProductReview
from app.modules.reviews.schemas import ReviewCreate, ReviewRead

router = APIRouter(prefix="/reviews", tags=["Reviews"])


@router.get("/me", response_model=list[ReviewRead])
def my_reviews(db: DB, user: CurrentUser):
    # Include hidden reviews for their author so moderated items cannot be reviewed twice.
    return db.scalars(select(ProductReview).where(ProductReview.user_id == user.id)
                      .order_by(ProductReview.created_at.desc(), ProductReview.id)).all()


@router.get("/product/{product_id}", response_model=list[ReviewRead])
def public_reviews(product_id: UUID, db: DB):
    return db.scalars(select(ProductReview).where(ProductReview.product_id == product_id, ProductReview.status == "visible")).all()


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
