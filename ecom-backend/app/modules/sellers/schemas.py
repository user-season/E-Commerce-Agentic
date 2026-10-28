from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class SellerApplicationCreate(BaseModel):
    shop_name: str = Field(min_length=3, max_length=200)
    slug: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=220)
    business_type: str = Field(pattern="^(individual|company)$")


class SellerApplicationRead(SellerApplicationCreate):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    applicant_id: UUID
    status: str
    rejection_reason: str | None


class ShopRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    owner_id: UUID
    name: str
    slug: str
    description: str | None
    status: str
    is_on_vacation: bool


class ShopUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    is_on_vacation: bool | None = None


class MemberInvite(BaseModel):
    user_id: UUID
    role: str = Field(default="STAFF", pattern="^(STAFF|MANAGER)$")


class RejectRequest(BaseModel):
    reason: str = Field(min_length=4, max_length=1000)
