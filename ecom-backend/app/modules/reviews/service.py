from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import conflict, not_found
from app.modules.catalog.models import Category, Product, ProductVariant
from app.modules.notifications.service import notify_user
from app.modules.orders.models import Order, OrderItem, ShopOrder
from app.modules.reviews.models import ProductReview
from app.modules.reviews.schemas import (
    ReviewCandidatePage,
    ReviewCreate,
    ReviewRead,
    SellerReviewPage,
    SellerReviewRead,
)
from app.modules.sellers.seller_models import Shop
from app.modules.users.user_models import User


def list_my_reviews(
    db: Session,
    user: User,
    product_id: UUID | None = None,
) -> list[ReviewRead]:
    stmt = (
        select(
            ProductReview,
            OrderItem.product_name.label("item_product_name"),
            OrderItem.sku_snapshot.label("sku"),
            Order.order_number.label("order_number"),
            Product.name.label("catalog_product_name"),
        )
        .join(OrderItem, OrderItem.id == ProductReview.order_item_id)
        .join(ShopOrder, ShopOrder.id == OrderItem.shop_order_id)
        .join(Order, Order.id == ShopOrder.order_id)
        .join(Product, Product.id == ProductReview.product_id)
        .where(ProductReview.user_id == user.id)
    )
    if product_id is not None:
        stmt = stmt.where(ProductReview.product_id == product_id)
    rows = db.execute(
        stmt.order_by(ProductReview.created_at.desc(), ProductReview.id)
    ).all()
    return [
        ReviewRead(
            id=review.id,
            product_id=review.product_id,
            user_id=review.user_id,
            order_item_id=review.order_item_id,
            rating=review.rating,
            comment=review.comment,
            status=review.status,
            seller_reply=review.seller_reply,
            seller_replied_at=review.seller_replied_at,
            created_at=review.created_at,
            product_name=item_product_name or catalog_product_name,
            sku=sku,
            order_number=order_number,
        )
        for review, item_product_name, sku, order_number, catalog_product_name in rows
    ]


def list_review_candidates(
    db: Session,
    user: User,
    page: int,
    page_size: int,
    product_id: UUID | None = None,
) -> ReviewCandidatePage:
    conditions = [
        Order.user_id == user.id,
        ShopOrder.status == "DELIVERED",
        ~select(ProductReview.id)
        .where(ProductReview.order_item_id == OrderItem.id)
        .exists(),
    ]
    if product_id is not None:
        conditions.append(OrderItem.product_id == product_id)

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
        .where(*conditions)
    )
    total = db.scalar(select(func.count()).select_from(candidate_query.subquery())) or 0
    rows = (
        db.execute(
            candidate_query.order_by(Order.created_at.desc(), Order.id, OrderItem.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .mappings()
        .all()
    )
    return ReviewCandidatePage(
        items=[dict(row) for row in rows],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=(total + page_size - 1) // page_size,
    )


def get_public_review_summary(
    db: Session,
    product_id: UUID,
    page: int,
    page_size: int,
) -> dict:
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
    conditions = (
        ProductReview.product_id == product_id,
        ProductReview.status == "visible",
    )
    average_rating, review_count = db.execute(
        select(
            func.coalesce(func.avg(ProductReview.rating), 0),
            func.count(ProductReview.id),
        ).where(*conditions)
    ).one()
    breakdown_rows = db.execute(
        select(ProductReview.rating, func.count(ProductReview.id))
        .where(*conditions)
        .group_by(ProductReview.rating)
    ).all()
    rating_breakdown = {str(star): 0 for star in range(5, 0, -1)}
    for star, star_count in breakdown_rows:
        if 1 <= int(star) <= 5:
            rating_breakdown[str(int(star))] = int(star_count)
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
        "rating_breakdown": rating_breakdown,
        "items": [
            {
                "id": item.id,
                "rating": item.rating,
                "comment": item.comment,
                "created_at": item.created_at.isoformat(),
                "seller_reply": item.seller_reply,
                "seller_replied_at": (
                    item.seller_replied_at.isoformat()
                    if item.seller_replied_at is not None
                    else None
                ),
            }
            for item in items
        ],
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": (total + page_size - 1) // page_size,
    }


def create_review(db: Session, user: User, payload: ReviewCreate) -> ReviewRead:
    item = db.get(OrderItem, payload.order_item_id)
    if not item:
        raise not_found("Order item")
    part = db.get(ShopOrder, item.shop_order_id)
    order = db.get(Order, part.order_id)
    if order.user_id != user.id or part.status != "DELIVERED":
        raise conflict("Review only your delivered purchases")
    if db.scalar(
        select(ProductReview).where(ProductReview.order_item_id == item.id)
    ):
        raise conflict("Item already reviewed")
    cleaned_comment = payload.comment.strip() if payload.comment else None
    review = ProductReview(
        user_id=user.id,
        product_id=item.product_id,
        order_item_id=item.id,
        rating=payload.rating,
        comment=cleaned_comment or None,
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    return ReviewRead(
        id=review.id,
        product_id=review.product_id,
        user_id=review.user_id,
        order_item_id=review.order_item_id,
        rating=review.rating,
        comment=review.comment,
        status=review.status,
        seller_reply=review.seller_reply,
        seller_replied_at=review.seller_replied_at,
        created_at=review.created_at,
        product_name=item.product_name,
        sku=item.sku_snapshot,
        order_number=order.order_number,
    )


def _map_seller_review_row(row) -> SellerReviewRead:
    review, product_name, product_slug, order_number, sku_snapshot, author_name = row
    return SellerReviewRead(
        id=review.id,
        product_id=review.product_id,
        product_name=product_name,
        product_slug=product_slug,
        order_item_id=review.order_item_id,
        order_number=order_number,
        sku_snapshot=sku_snapshot,
        author_name=(author_name or "").strip() or "Khách hàng",
        rating=review.rating,
        comment=review.comment,
        status=review.status,
        seller_reply=review.seller_reply,
        seller_replied_at=review.seller_replied_at,
        created_at=review.created_at,
    )


def list_seller_shop_reviews(
    db: Session,
    shop_id: UUID,
    page: int = 1,
    page_size: int = 20,
    rating: int | None = None,
    replied: bool | None = None,
    product_id: UUID | None = None,
    search: str | None = None,
) -> SellerReviewPage:
    # Aggregate shop-wide review summary (unfiltered)
    summary_avg, total_reviews = db.execute(
        select(
            func.coalesce(func.avg(ProductReview.rating), 0),
            func.count(ProductReview.id),
        )
        .join(Product, Product.id == ProductReview.product_id)
        .where(Product.shop_id == shop_id)
    ).one()
    unreplied_count = (
        db.scalar(
            select(func.count(ProductReview.id))
            .join(Product, Product.id == ProductReview.product_id)
            .where(
                Product.shop_id == shop_id,
                or_(
                    ProductReview.seller_reply.is_(None),
                    ProductReview.seller_reply == "",
                ),
            )
        )
        or 0
    )

    conditions = [Product.shop_id == shop_id]
    if rating is not None:
        conditions.append(ProductReview.rating == rating)
    if replied is True:
        conditions.append(ProductReview.seller_reply.is_not(None))
        conditions.append(ProductReview.seller_reply != "")
    elif replied is False:
        conditions.append(
            or_(
                ProductReview.seller_reply.is_(None),
                ProductReview.seller_reply == "",
            )
        )
    if product_id is not None:
        conditions.append(ProductReview.product_id == product_id)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        conditions.append(
            or_(
                Product.name.ilike(pattern),
                Order.order_number.ilike(pattern),
                OrderItem.sku_snapshot.ilike(pattern),
                User.full_name.ilike(pattern),
                ProductReview.comment.ilike(pattern),
            )
        )

    base_stmt = (
        select(
            ProductReview,
            Product.name.label("product_name"),
            Product.slug.label("product_slug"),
            Order.order_number.label("order_number"),
            OrderItem.sku_snapshot.label("sku_snapshot"),
            User.full_name.label("author_name"),
        )
        .join(Product, Product.id == ProductReview.product_id)
        .join(OrderItem, OrderItem.id == ProductReview.order_item_id)
        .join(ShopOrder, ShopOrder.id == OrderItem.shop_order_id)
        .join(Order, Order.id == ShopOrder.order_id)
        .join(User, User.id == ProductReview.user_id)
        .where(*conditions)
    )

    filtered_total = (
        db.scalar(select(func.count()).select_from(base_stmt.subquery())) or 0
    )
    rows = db.execute(
        base_stmt.order_by(ProductReview.created_at.desc(), ProductReview.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return SellerReviewPage(
        items=[_map_seller_review_row(row) for row in rows],
        average_rating=round(float(summary_avg), 2),
        total_reviews=int(total_reviews),
        unreplied_count=int(unreplied_count),
        page=page,
        page_size=page_size,
        total=int(filtered_total),
        total_pages=(int(filtered_total) + page_size - 1) // page_size,
    )


def reply_to_seller_review(
    db: Session,
    shop_id: UUID,
    review_id: UUID,
    actor: User,
    reply_text: str,
) -> SellerReviewRead:
    row = db.execute(
        select(
            ProductReview,
            Product.name.label("product_name"),
            Product.slug.label("product_slug"),
            Order.order_number.label("order_number"),
            OrderItem.sku_snapshot.label("sku_snapshot"),
            User.full_name.label("author_name"),
        )
        .join(Product, Product.id == ProductReview.product_id)
        .join(OrderItem, OrderItem.id == ProductReview.order_item_id)
        .join(ShopOrder, ShopOrder.id == OrderItem.shop_order_id)
        .join(Order, Order.id == ShopOrder.order_id)
        .join(User, User.id == ProductReview.user_id)
        .where(ProductReview.id == review_id, Product.shop_id == shop_id)
    ).first()
    if row is None:
        raise not_found("Review")

    review = row[0]
    review.seller_reply = reply_text
    review.seller_replied_at = datetime.now(timezone.utc)
    review.seller_replied_by = actor.id
    notify_user(
        db,
        user_id=review.user_id,
        category="review",
        title="Gian hàng đã phản hồi đánh giá của bạn",
        body=f"Gian hàng đã phản hồi đánh giá cho sản phẩm {row[1]}: {reply_text[:160]}",
        link_url=f"/products/{review.product_id}?tab=reviews",
    )
    db.commit()
    db.refresh(review)

    return _map_seller_review_row(
        (review, row[1], row[2], row[3], row[4], row[5])
    )
