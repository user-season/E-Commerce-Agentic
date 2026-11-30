from decimal import Decimal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class CategoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    slug: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=180)
    parent_id: UUID | None = None


class CategoryRead(CategoryCreate):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    is_active: bool


class BrandCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    slug: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class BrandRead(BrandCreate):
    model_config = ConfigDict(from_attributes=True)
    id: UUID


class ProductCreate(BaseModel):
    shop_id: UUID
    category_id: UUID
    brand_id: UUID | None = None
    name: str = Field(min_length=3, max_length=255)
    slug: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=300)
    description: str | None = None


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=255)
    description: str | None = None
    category_id: UUID | None = None
    brand_id: UUID | None = None


class ProductRead(ProductCreate):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    status: str


class VariantCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=100)
    price: Decimal = Field(ge=0, max_digits=18, decimal_places=2)
    attributes: dict[str, str] = Field(default_factory=dict)
    stock: int = Field(default=0, ge=0)


class VariantUpdate(BaseModel):
    price: Decimal | None = Field(default=None, ge=0, max_digits=18, decimal_places=2)
    attributes: dict[str, str] | None = None
    is_active: bool | None = None


class VariantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    product_id: UUID
    sku: str
    price: Decimal
    attributes: dict
    is_active: bool
    available_quantity: int = 0


class ProductModerate(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")
    reason: str | None = Field(default=None, max_length=1000)


class ImageCreate(BaseModel):
    url: HttpUrl
    variant_id: UUID | None = None
    sort_order: int = Field(default=0, ge=0)


class ImageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    product_id: UUID
    variant_id: UUID | None
    url: str
    sort_order: int


class SellerVariantRead(VariantRead):
    quantity_on_hand: int
    quantity_reserved: int


class SellerProductDetail(ProductRead):
    variants: list[SellerVariantRead]
    images: list[ImageRead]
    rejection_reason: str | None = None


class PublicProductRead(BaseModel):
    id: UUID
    shop_id: UUID
    shop_name: str
    name: str
    slug: str
    category_id: UUID
    min_price: Decimal
    average_rating: float = 0.0
    review_count: int = 0
    sold_count: int = 0
    thumbnail_url: str | None
    selected_variant: VariantRead
    created_at: str | None = None


class PublicProductPage(BaseModel):
    items: list[PublicProductRead]
    page: int
    page_size: int
    total: int
    total_pages: int


class PublicShopSummary(BaseModel):
    id: UUID
    name: str
    slug: str
    description: str | None = None
    logo_url: str | None = None
    product_count: int = 0
    average_rating: float = 0.0
    review_count: int = 0
    created_at: str | None = None


class PublicProductDetail(PublicProductRead):
    description: str | None
    variants: list[VariantRead]
    images: list[ImageRead]
    brand_id: UUID | None = None
    brand_name: str | None = None
    category_name: str | None = None
    category_path: list[str] = Field(default_factory=list)
    published_at: str | None = None
    max_price: Decimal | None = None
    total_stock: int = 0
    shop: PublicShopSummary | None = None


class EmbeddingSyncRequest(BaseModel):
    base_url: str | None = Field(default=None, max_length=300)
    api_key: str | None = Field(default=None, max_length=300)
    model: str | None = Field(default=None, max_length=120)
    batch_size: int = Field(default=32, ge=1, le=128)


class EmbeddingSyncResponse(BaseModel):
    total_approved: int
    updated: int
    skipped: int
