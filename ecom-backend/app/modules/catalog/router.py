import json
from decimal import Decimal
from uuid import UUID
from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select
from app.api.deps import DB, CurrentUser, AdminUser, ensure_shop_access
from app.core.errors import conflict, not_found
from app.modules.catalog import embedding_sync, hybrid_search, repository, schemas, service
from app.modules.catalog.embedding_models import ProductEmbedding  # noqa: F401
from app.modules.catalog.models import Brand, Category, Product, ProductImage
from app.modules.sellers.seller_models import Shop

router = APIRouter(tags=["Catalog"])


@router.get("/categories", response_model=list[schemas.CategoryRead])
def list_categories(db: DB):
    return db.scalars(select(Category).where(Category.is_active.is_(True))).all()


@router.post("/admin/categories", response_model=schemas.CategoryRead, status_code=201)
def create_category(payload: schemas.CategoryCreate, db: DB, admin: AdminUser):
    if db.scalar(select(Category.id).where(Category.slug == payload.slug)):
        raise conflict("Category slug exists")
    if payload.parent_id and not db.get(Category, payload.parent_id):
        raise not_found("Parent category")
    item = Category(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.get("/brands", response_model=list[schemas.BrandRead])
def list_brands(db: DB):
    return db.scalars(select(Brand)).all()


@router.post("/admin/brands", response_model=schemas.BrandRead, status_code=201)
def create_brand(payload: schemas.BrandCreate, db: DB, admin: AdminUser):
    if db.scalar(select(Brand.id).where(Brand.slug == payload.slug)):
        raise conflict("Brand slug exists")
    item = Brand(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.get("/products", response_model=schemas.PublicProductPage)
def list_products(
    db: DB,
    category_id: UUID | None = None,
    search: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort: str = Query(
        default="newest",
        pattern="^(newest|price_asc|price_desc|best_selling|top_rated)$",
    ),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    min_rating: Decimal | None = Query(default=None, ge=0, le=5),
    min_sold: int | None = Query(default=None, ge=0),
    brand: str | None = Query(default=None, min_length=1, max_length=100),
    attributes: str | None = Query(default=None, max_length=2048),
    in_stock: bool | None = None,
    shop_id: UUID | None = None,
    search_mode: str = Query(default="hybrid", pattern="^(hybrid|keyword|bm25)$"),
):
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(status_code=422, detail="min_price must be less than or equal to max_price")
    try:
        variant_attributes = json.loads(attributes) if attributes else None
    except json.JSONDecodeError as error:
        raise HTTPException(status_code=422, detail="attributes must be a JSON object") from error
    if variant_attributes is not None and (
        not isinstance(variant_attributes, dict)
        or len(variant_attributes) > 8
        or any(
            not isinstance(key, str) or not key.strip() or len(key) > 40
            or not isinstance(value, str) or len(value) > 80
            for key, value in variant_attributes.items()
        )
    ):
        raise HTTPException(status_code=422, detail="attributes must contain bounded string keys and values")
    return hybrid_search.hybrid_public_products(
        db, category_id, search, page, page_size, sort, min_price, max_price,
        min_rating, min_sold, brand, variant_attributes, in_stock, shop_id,
        search_mode=search_mode,
    )


@router.post("/admin/products/embeddings/sync", response_model=schemas.EmbeddingSyncResponse)
def sync_product_embeddings_endpoint(
    payload: schemas.EmbeddingSyncRequest,
    db: DB,
    admin: AdminUser,
):
    del admin
    try:
        return embedding_sync.backfill_product_embeddings(
            db,
            base_url=payload.base_url,
            api_key=payload.api_key,
            model=payload.model,
            batch_size=payload.batch_size,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None

@router.get("/products/{product_id}", response_model=schemas.PublicProductDetail)
def detail(product_id: UUID, db: DB):
    product = db.get(Product, product_id)
    if not product or product.status != "approved":
        raise not_found("Product")
    category = db.get(Category, product.category_id)
    if not category or not category.is_active:
        raise not_found("Product")
    shop = db.get(Shop, product.shop_id)
    if not shop or shop.status != "active" or shop.is_on_vacation:
        raise not_found("Product")
    variants = repository.public_variants(db, product.id)
    if not variants:
        raise not_found("Product")
    selected_variant = next((variant for variant in variants if variant.available_quantity > 0), variants[0])
    images = db.scalars(select(ProductImage).where(ProductImage.product_id == product.id)
                        .order_by(ProductImage.sort_order, ProductImage.id)).all()
    average_rating, review_count, sold_count = repository.public_product_stats(db, product.id)
    brand = db.get(Brand, product.brand_id) if product.brand_id else None
    category_path = repository.category_path_names(db, category)
    shop_product_count, shop_avg_rating, shop_review_count = repository.public_shop_stats(db, shop.id)
    prices = [variant.price for variant in variants]
    total_stock = sum(max(0, variant.available_quantity) for variant in variants)
    return schemas.PublicProductDetail(
        id=product.id, shop_id=shop.id, shop_name=shop.name,
        name=product.name, slug=product.slug, category_id=product.category_id,
        min_price=min(prices),
        max_price=max(prices),
        total_stock=total_stock,
        thumbnail_url=images[0].url if images else None,
        selected_variant=selected_variant, description=product.description,
        variants=variants, images=images,
        brand_id=product.brand_id,
        brand_name=brand.name if brand else None,
        category_name=category.name,
        category_path=category_path,
        average_rating=average_rating,
        review_count=review_count,
        sold_count=sold_count,
        published_at=product.published_at.isoformat() if product.published_at else None,
        created_at=product.created_at.isoformat() if product.created_at else None,
        shop=schemas.PublicShopSummary(
            id=shop.id,
            name=shop.name,
            slug=shop.slug,
            description=shop.description,
            logo_url=shop.logo_url,
            product_count=shop_product_count,
            average_rating=shop_avg_rating,
            review_count=shop_review_count,
            created_at=shop.created_at.isoformat() if shop.created_at else None,
        ),
    )

@router.get("/products/{product_id}/variants", response_model=list[schemas.VariantRead])
def public_variants(product_id: UUID, db: DB):
    detail(product_id, db)
    return repository.public_variants(db, product_id)



@router.post("/seller/products", response_model=schemas.ProductRead, status_code=201)
def create_product(payload: schemas.ProductCreate, db: DB, user: CurrentUser):
    return service.create_product(db, user, payload)


@router.get("/seller/shops/{shop_id}/products", response_model=list[schemas.ProductRead])
def seller_products(
    shop_id: UUID,
    db: DB,
    user: CurrentUser,
    status: str | None = Query(default=None, pattern="^(draft|pending|approved|rejected)$"),
    search: str | None = Query(default=None, max_length=100),
):
    ensure_shop_access(db, user, shop_id)
    query = select(Product).where(Product.shop_id == shop_id)
    if status is not None:
        query = query.where(Product.status == status)
    term = (search or "").strip()
    if term:
        query = query.where(Product.name.icontains(term, autoescape=True))
    return db.scalars(query.order_by(Product.created_at.desc(), Product.id)).all()


@router.get("/seller/products/{product_id}", response_model=schemas.SellerProductDetail)
def seller_product_detail(product_id: UUID, db: DB, user: CurrentUser):
    return service.seller_product_detail(db, user, product_id)


@router.patch("/seller/products/{product_id}", response_model=schemas.ProductRead)
def edit_product(product_id: UUID, payload: schemas.ProductUpdate, db: DB, user: CurrentUser):
    return service.update_product(db, user, product_id, payload)


@router.post("/seller/products/{product_id}/variants", response_model=schemas.VariantRead, status_code=201)
def add_variant(product_id: UUID, payload: schemas.VariantCreate, db: DB, user: CurrentUser):
    return service.add_variant(db, user, product_id, payload)


@router.patch("/seller/products/{product_id}/variants/{variant_id}", response_model=schemas.VariantRead)
def edit_variant(
    product_id: UUID,
    variant_id: UUID,
    payload: schemas.VariantUpdate,
    db: DB,
    user: CurrentUser,
):
    return service.update_variant(db, user, product_id, variant_id, payload)


@router.post("/seller/products/{product_id}/submit", response_model=schemas.ProductRead)
def submit_product(product_id: UUID, db: DB, user: CurrentUser):
    return service.submit_product(db, user, product_id)


@router.get("/admin/products/pending", response_model=list[schemas.ProductRead])
def pending_products(db: DB, admin: AdminUser):
    return db.scalars(select(Product).where(Product.status == "pending")).all()


@router.post("/admin/products/{product_id}/moderate", response_model=schemas.ProductRead)
def moderate_product(product_id: UUID, payload: schemas.ProductModerate, db: DB, admin: AdminUser):
    return service.moderate(db, admin, product_id, payload.decision, payload.reason)


@router.post("/seller/products/{product_id}/images", response_model=schemas.ImageRead, status_code=201)
def add_product_image(product_id: UUID, payload: schemas.ImageCreate, db: DB, user: CurrentUser):
    return service.add_image(db, user, product_id, payload)


@router.delete("/seller/products/{product_id}/images/{image_id}", status_code=204)
def delete_product_image(product_id: UUID, image_id: UUID, db: DB, user: CurrentUser):
    service.delete_image(db, user, product_id, image_id)
