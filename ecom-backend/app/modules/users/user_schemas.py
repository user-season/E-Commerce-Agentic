from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class AddressCreate(BaseModel):
    recipient_name: str = Field(min_length=2, max_length=150)
    recipient_phone: str = Field(min_length=8, max_length=20)
    province: str = Field(min_length=1, max_length=100)
    district: str = Field(min_length=1, max_length=100)
    ward: str = Field(min_length=1, max_length=100)
    address_line: str = Field(min_length=3)
    is_default: bool = False


class AddressRead(AddressCreate):
    model_config = ConfigDict(from_attributes=True)
    id: UUID


class FavoriteRead(BaseModel):
    product_id: UUID
