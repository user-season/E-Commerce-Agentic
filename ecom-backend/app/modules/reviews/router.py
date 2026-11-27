from uuid import UUID

from fastapi import APIRouter, Query

from app.api.deps import DB, CurrentUser, ensure_shop_access
from app.modules.reviews import service as review_service
from app.modules.reviews.schemas import (
    PublicReviewSummaryPage,
    ReviewCandidatePage,
    ReviewCreate,
    ReviewRead,
    SellerReviewPage,
    SellerReviewRead,
    SellerReviewReplyCreate,
)

router = APIRouter(prefix="/reviews", tags=["Reviews"])
seller_router = APIRouter(prefix="/seller/shops", tags=["Seller Reviews"])


@router.get("/me", response_model=list[ReviewRead])
def my_reviews(
    db: DB,
    user: CurrentUser,
    product_id: UUID | None = None,
):
    # Include hidden reviews for their author so moderated items cannot be reviewed twice.
    return review_service.list_my_reviews(db, user, product_id=product_id)


@router.get("/candidates", response_model=ReviewCandidatePage)
def review_candidates(
    db: DB,
    user: CurrentUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    product_id: UUID | None = None,
):
    return review_service.list_review_candidates(
        db,
        user,
        page=page,
        page_size=page_size,
        product_id=product_id,
    )


def _public_review_summary(db: DB, product_id: UUID, page: int, page_size: int):
    return review_service.get_public_review_summary(db, product_id, page, page_size)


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
    return review_service.create_review(db, user, payload)


@seller_router.get("/{shop_id}/reviews", response_model=SellerReviewPage)
def seller_shop_reviews(
    shop_id: UUID,
    db: DB,
    user: CurrentUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    rating: int | None = Query(default=None, ge=1, le=5),
    replied: bool | None = None,
    product_id: UUID | None = None,
    search: str | None = Query(default=None, max_length=200),
):
    ensure_shop_access(db, user, shop_id)
    return review_service.list_seller_shop_reviews(
        db,
        shop_id=shop_id,
        page=page,
        page_size=page_size,
        rating=rating,
        replied=replied,
        product_id=product_id,
        search=search,
    )


@seller_router.post(
    "/{shop_id}/reviews/{review_id}/reply",
    response_model=SellerReviewRead,
)
def seller_reply_review(
    shop_id: UUID,
    review_id: UUID,
    payload: SellerReviewReplyCreate,
    db: DB,
    user: CurrentUser,
):
    ensure_shop_access(db, user, shop_id)
    return review_service.reply_to_seller_review(
        db,
        shop_id=shop_id,
        review_id=review_id,
        actor=user,
        reply_text=payload.reply,
    )
