from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str = Field(min_length=2, max_length=150)
    phone: str | None = Field(default=None, max_length=20)

    @field_validator("phone", mode="before")
    @classmethod
    def normalize_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip() if isinstance(value, str) else str(value).strip()
        if not cleaned:
            return None
        if len(cleaned) < 8 or len(cleaned) > 20:
            raise ValueError("Phone number must be between 8 and 20 characters")
        return cleaned


class DeleteAccountRequest(BaseModel):
    current_password: str | None = Field(default=None, max_length=128)
    confirmation: str = Field(min_length=1, max_length=255)


class AddressCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    recipient_name: str = Field(min_length=2, max_length=150)
    recipient_phone: str = Field(min_length=8, max_length=20)
    province: str = Field(min_length=1, max_length=100)
    district: str = Field(default="", max_length=100)
    ward: str = Field(default="", max_length=100)
    address_line: str = Field(min_length=3)
    is_default: bool = False


class AddressRead(AddressCreate):
    model_config = ConfigDict(from_attributes=True)
    id: UUID


class FavoriteRead(BaseModel):
    product_id: UUID
