from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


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


class PublicReviewSummaryItem(BaseModel):
    rating: int
    comment: str | None
    created_at: str


class PublicReviewSummaryPage(BaseModel):
    average_rating: float
    review_count: int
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
