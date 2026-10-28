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
