"""Explicit admin read models; never expose account credentials or tokens."""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.modules.catalog.schemas import ImageRead, ProductRead, VariantRead


class AddressDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    recipient_name: str
    recipient_phone: str
    province: str
    district: str
    ward: str
    address_line: str
    is_default: bool


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    email: str
    full_name: str
    phone: str | None
    status: str


class UserCounts(BaseModel):
    orders: int
    shops: int


class UserDetail(UserSummary):
    roles: list[str]
    created_at: datetime
    addresses: list[AddressDetail]
    counts: UserCounts


class ShopCounts(BaseModel):
    products: int
    orders: int


class ShopDetail(BaseModel):
    id: UUID
    owner_id: UUID
    name: str
    slug: str
    status: str
    description: str | None
    logo_url: str | None
    banner_url: str | None
    is_on_vacation: bool
    created_at: datetime
    owner: UserSummary
    counts: ShopCounts


class ProductAdminDetail(ProductRead):
    shop_name: str
    category_name: str
    brand_name: str | None
    created_at: datetime
    variants: list[VariantRead]
    images: list[ImageRead]


class SellerApplicationDetail(BaseModel):
    id: UUID
    applicant_id: UUID
    shop_name: str
    slug: str
    business_type: str
    status: str
    reviewed_by: UUID | None
    rejection_reason: str | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    applicant: UserSummary
