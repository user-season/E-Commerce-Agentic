from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product import Product
from app.schemas.product import ProductCreate


class ProductRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list(self, *, offset: int, limit: int) -> list[Product]:
        result = await self.db.scalars(
            select(Product).order_by(Product.created_at.desc(), Product.id).offset(offset).limit(limit)
        )
        return list(result.all())

    async def get(self, product_id: UUID) -> Product | None:
        return await self.db.get(Product, product_id)

    async def slug_exists(self, slug: str) -> bool:
        return (await self.db.scalar(select(Product.id).where(Product.slug == slug))) is not None

    async def create(self, data: ProductCreate) -> Product:
        product = Product(**data.model_dump())
        self.db.add(product)
        await self.db.flush()
        await self.db.refresh(product)
        return product
