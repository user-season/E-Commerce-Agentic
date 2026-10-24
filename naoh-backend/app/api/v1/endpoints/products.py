from uuid import UUID

from fastapi import APIRouter, Query, status

from app.db.session import DbSession
from app.schemas.product import ProductCreate, ProductRead
from app.services.product import ProductService

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("", response_model=list[ProductRead])
async def list_products(
    db: DbSession,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
):
    return await ProductService(db).list(offset=offset, limit=limit)


@router.get("/{product_id}", response_model=ProductRead)
async def get_product(product_id: UUID, db: DbSession):
    return await ProductService(db).get(product_id)


@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
async def create_product(payload: ProductCreate, db: DbSession):
    # Demo endpoint only. Protect with seller/admin authorization before production.
    return await ProductService(db).create(payload)
