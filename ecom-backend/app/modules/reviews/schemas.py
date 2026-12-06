from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator


class ReviewCreate(BaseModel):
    order_item_id: UUID
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=2000)


class ReviewRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    product_id: UUID
    user_id: UUID
    order_item_id: UUID
    rating: int
    comment: str | None
    status: str = "visible"
    seller_reply: str | None = None
    seller_replied_at: datetime | None = None
    created_at: datetime | None = None
    product_name: str | None = None
    sku: str | None = None
    order_number: str | None = None


class PublicReviewSummaryItem(BaseModel):
    id: UUID
    rating: int
    comment: str | None
    created_at: str
    seller_reply: str | None = None
    seller_replied_at: str | None = None


class PublicReviewSummaryPage(BaseModel):
    average_rating: float
    review_count: int
    rating_breakdown: dict[str, int] = Field(default_factory=dict)
    items: list[PublicReviewSummaryItem]
    page: int
    page_size: int
    total: int
    total_pages: int


class ReviewCandidate(BaseModel):
    id: UUID
    product_id: UUID
    product_name: str
    sku: str
    order_number: str
    shop_name: str


class ReviewCandidatePage(BaseModel):
    items: list[ReviewCandidate]
    page: int
    page_size: int
    total: int
    total_pages: int


class SellerReviewReplyCreate(BaseModel):
    reply: str = Field(min_length=1, max_length=2000)

    @field_validator("reply")
    @classmethod
    def validate_reply_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Reply cannot be empty")
        return cleaned


class SellerReviewRead(BaseModel):
    id: UUID
    product_id: UUID
    product_name: str
    product_slug: str
    order_item_id: UUID
    order_number: str
    sku_snapshot: str
    author_name: str
    rating: int
    comment: str | None
    status: str
    seller_reply: str | None
    seller_replied_at: datetime | None
    created_at: datetime


class SellerReviewPage(BaseModel):
    items: list[SellerReviewRead]
    average_rating: float
    total_reviews: int
    unreplied_count: int
    page: int
    page_size: int
    total: int
    total_pages: int
