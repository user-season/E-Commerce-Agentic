from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    message: str = Field(min_length=1, max_length=4000)
    conversation_id: UUID | None = None

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        if not value:
            raise ValueError("message must not be blank")
        return value


class SearchProductsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    search: str | None = Field(default=None, max_length=100)
    category_id: UUID | None = None
    min_price: Decimal | None = Field(default=None, ge=0)
    max_price: Decimal | None = Field(default=None, ge=0)
    min_rating: Decimal | None = Field(default=None, ge=0, le=5)
    min_sold: int | None = Field(default=None, ge=0)
    sort: Literal["newest", "price_asc", "price_desc"] = "newest"
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=8, ge=1, le=20)

    @model_validator(mode="after")
    def price_range_is_valid(self) -> "SearchProductsArgs":
        if (self.min_price is not None and self.max_price is not None
                and self.min_price > self.max_price):
            raise ValueError("min_price must not exceed max_price")
        return self

    def backend_params(self) -> dict[str, Any]:
        return {
            key: str(value) if isinstance(value, (Decimal, UUID)) else value
            for key, value in self.model_dump(exclude_none=True).items()
        }


class ProductCard(BaseModel):
    id: UUID
    name: str
    slug: str
    category_id: UUID
    min_price: Decimal
    average_rating: float
    review_count: int
    sold_count: int
    thumbnail_url: str | None
    selected_variant: dict[str, Any]


class ChatResponse(BaseModel):
    conversation_id: UUID
    answer: str
    products: list[ProductCard] = Field(default_factory=list)


class StoredMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
