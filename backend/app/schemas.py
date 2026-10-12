from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CleanModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


class RegisterRequest(CleanModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    role: Literal["customer", "seller"] = "customer"
    store_name: str | None = Field(default=None, min_length=2, max_length=160)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.lower()
        if "@" not in value or value.startswith("@") or value.endswith("@"):
            raise ValueError("Email không hợp lệ")
        return value

    @field_validator("password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        if not any(char.isalpha() for char in value) or not any(char.isdigit() for char in value):
            raise ValueError("Mật khẩu phải chứa cả chữ và số")
        return value


class LoginRequest(CleanModel):
    email: str
    password: str


class RefreshRequest(CleanModel):
    refresh_token: str = Field(min_length=20)


class ProfileUpdateRequest(CleanModel):
    full_name: str = Field(min_length=2, max_length=150)
    phone: str | None = Field(default=None, max_length=30)


class PasswordChangeRequest(CleanModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def strong_new_password(cls, value: str) -> str:
        if not any(char.isalpha() for char in value) or not any(char.isdigit() for char in value):
            raise ValueError("Mật khẩu mới phải chứa cả chữ và số")
        return value


class AddressRequest(CleanModel):
    label: str = Field(default="Nhà riêng", max_length=50)
    receiver_name: str = Field(min_length=2, max_length=150)
    phone: str = Field(min_length=8, max_length=30)
    address_line: str = Field(min_length=5, max_length=255)
    ward: str | None = Field(default=None, max_length=120)
    district: str | None = Field(default=None, max_length=120)
    city: str = Field(min_length=2, max_length=120)
    postal_code: str | None = Field(default=None, max_length=20)
    is_default: bool = False


class CartItemRequest(CleanModel):
    variant_id: int = Field(gt=0)
    quantity: int = Field(ge=1, le=99)


class CartQuantityRequest(CleanModel):
    quantity: int = Field(ge=1, le=99)


class GuestCartMergeRequest(CleanModel):
    guest_token: str = Field(min_length=20, max_length=80)


class CheckoutRequest(CleanModel):
    address_id: int = Field(gt=0)
    payment_method: Literal["cod", "bank_card", "e_wallet", "bank_transfer"]
    shipping_method: Literal["economy", "standard", "express"] = "standard"
    voucher_code: str | None = Field(default=None, max_length=50)
    customer_note: str = Field(default="", max_length=500)
    idempotency_key: str = Field(min_length=8, max_length=100)


class GuestCheckoutItem(CleanModel):
    variant_id: int = Field(gt=0)
    quantity: int = Field(ge=1, le=99)


class GuestCheckoutRequest(CleanModel):
    email: str = Field(min_length=5, max_length=255)
    address: AddressRequest
    items: list[GuestCheckoutItem] = Field(min_length=1, max_length=50)
    payment_method: Literal["cod", "bank_card", "e_wallet", "bank_transfer"]
    shipping_method: Literal["economy", "standard", "express"] = "standard"
    customer_note: str = Field(default="", max_length=500)


class StoreRequest(CleanModel):
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=3000)
    logo_url: str | None = None
    banner_url: str | None = None
    contact_email: str | None = Field(default=None, max_length=255)
    contact_phone: str | None = Field(default=None, max_length=30)


class VariantRequest(CleanModel):
    sku: str = Field(min_length=2, max_length=100)
    title: str = Field(min_length=1, max_length=160)
    attributes: dict[str, Any] = Field(default_factory=dict)
    price: float = Field(gt=0)
    compare_at_price: float | None = Field(default=None, gt=0)
    stock_quantity: int = Field(default=0, ge=0)
    low_stock_threshold: int = Field(default=5, ge=0)


class ProductRequest(CleanModel):
    name: str = Field(min_length=3, max_length=220)
    category_id: int = Field(gt=0)
    brand_id: int | None = Field(default=None, gt=0)
    short_description: str = Field(default="", max_length=500)
    description: str = Field(default="", max_length=10000)
    specifications: dict[str, Any] = Field(default_factory=dict)
    image_urls: list[str] = Field(default_factory=list, max_length=10)
    variants: list[VariantRequest] = Field(min_length=1, max_length=50)
    submit_for_review: bool = True


class InventoryRequest(CleanModel):
    stock_quantity: int = Field(ge=0)
    low_stock_threshold: int = Field(default=5, ge=0)


class OrderStatusRequest(CleanModel):
    status: Literal["confirmed", "processing", "ready_to_ship", "shipping", "delivered", "cancelled"]
    tracking_number: str | None = Field(default=None, max_length=100)
    carrier: str | None = Field(default=None, max_length=100)
    note: str = Field(default="", max_length=500)


class ReviewRequest(CleanModel):
    order_item_id: int = Field(gt=0)
    rating: int = Field(ge=1, le=5)
    title: str = Field(default="", max_length=160)
    content: str = Field(default="", max_length=3000)
    media_urls: list[str] = Field(default_factory=list, max_length=5)


class ReturnRequest(CleanModel):
    reason: str = Field(min_length=3, max_length=100)
    description: str = Field(default="", max_length=3000)
    evidence_urls: list[str] = Field(default_factory=list, max_length=5)


class ModerationRequest(CleanModel):
    status: Literal["active", "rejected", "archived"]
    reason: str = Field(default="", max_length=1000)


class UserStatusRequest(CleanModel):
    status: Literal["active", "suspended", "disabled"]
    reason: str = Field(default="", max_length=500)


class MessageRequest(CleanModel):
    content: str = Field(min_length=1, max_length=2000)


class VoucherRequest(CleanModel):
    code: str = Field(min_length=2, max_length=50)
    discount_type: Literal["percent", "fixed"]
    discount_value: float = Field(gt=0)
    min_order_value: float = Field(default=0, ge=0)
    max_discount: float | None = Field(default=None, gt=0)
    usage_limit: int | None = Field(default=None, gt=0)
    starts_at: str | None = None
    ends_at: str
    is_active: bool = True


class VoucherValidationRequest(CleanModel):
    code: str = Field(min_length=2, max_length=50)
    store_id: int = Field(gt=0)
    subtotal: float = Field(ge=0)


class ReturnStatusRequest(CleanModel):
    status: Literal["approved", "rejected", "item_received", "refunded", "closed"]
    resolution_note: str = Field(default="", max_length=1000)


class ReviewReplyRequest(CleanModel):
    reply: str = Field(min_length=1, max_length=1000)


class WithdrawalRequest(CleanModel):
    amount: float = Field(gt=0)
    bank_account: str = Field(min_length=4, max_length=120)
    bank_name: str = Field(min_length=2, max_length=120)
    account_holder: str = Field(min_length=2, max_length=150)


class CategoryRequest(CleanModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str | None = Field(default=None, max_length=140)
    parent_id: int | None = Field(default=None, gt=0)
    image_url: str | None = None
    is_active: bool = True
    sort_order: int = 0


class BrandRequest(CleanModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str | None = Field(default=None, max_length=140)
    logo_url: str | None = None
    is_active: bool = True


class ContentBlockRequest(CleanModel):
    key: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=2, max_length=180)
    body: str = Field(default="", max_length=5000)
    image_url: str | None = None
    link_url: str | None = None
    placement: Literal["home_banner", "policy", "blog", "announcement"] = "home_banner"
    is_active: bool = True
    sort_order: int = 0


class SystemSettingRequest(CleanModel):
    value: dict[str, Any]
