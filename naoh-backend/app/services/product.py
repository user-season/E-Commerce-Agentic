from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.product import ProductRepository
from app.schemas.product import ProductCreate


class ProductService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = ProductRepository(db)

    async def list(self, offset: int, limit: int):
        return await self.repo.list(offset=offset, limit=limit)

    async def get(self, product_id: UUID):
        product = await self.repo.get(product_id)
        if product is None:
            raise HTTPException(status_code=404, detail="Product not found")
        return product

    async def create(self, data: ProductCreate):
        if await self.repo.slug_exists(data.slug):
            raise HTTPException(status_code=409, detail="Product slug already exists")
        try:
            product = await self.repo.create(data)
            await self.db.commit()
        except IntegrityError:
            await self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Product slug already exists",
            ) from None
        return product
