from uuid import UUID
from fastapi import APIRouter
from sqlalchemy import select
from app.api.deps import DB, CurrentUser, ensure_shop_access
from app.core.errors import conflict, not_found
from app.modules.catalog.models import Product, ProductVariant
from app.modules.inventory.models import Inventory, InventoryMovement
from app.modules.inventory.schemas import StockAdjustment, StockRead

router = APIRouter(prefix="/seller/inventory", tags=["Inventory"])


@router.get("/{variant_id}", response_model=StockRead)
def get_stock(variant_id: UUID, db: DB, user: CurrentUser):
    variant = db.get(ProductVariant, variant_id)
    if not variant:
        raise not_found("Variant")
    product = db.get(Product, variant.product_id)
    ensure_shop_access(db, user, product.shop_id)
    return db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))


@router.post("/{variant_id}/adjust", response_model=StockRead)
def adjust_stock(variant_id: UUID, payload: StockAdjustment, db: DB, user: CurrentUser):
    variant = db.get(ProductVariant, variant_id)
    if not variant:
        raise not_found("Variant")
    product = db.get(Product, variant.product_id)
    ensure_shop_access(db, user, product.shop_id)
    stock = db.scalar(select(Inventory).where(Inventory.variant_id == variant_id).with_for_update())
    if not stock:
        raise not_found("Inventory")
    if stock.quantity_on_hand + payload.delta < stock.quantity_reserved:
        raise conflict("Cannot reduce stock below already reserved quantity")
    stock.quantity_on_hand += payload.delta
    db.add(InventoryMovement(variant_id=variant_id, quantity_delta=payload.delta, movement_type="ADJUSTMENT"))
    db.commit()
    db.refresh(stock)
    return stock
