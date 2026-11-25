from uuid import UUID
from fastapi import APIRouter, Query
from sqlalchemy import select
from app.api.deps import DB, CurrentUser, ensure_shop_access
from app.core.errors import conflict, not_found
from app.modules.catalog.models import Product, ProductVariant
from app.modules.inventory.models import Inventory, InventoryMovement
from app.modules.inventory.schemas import LowStockItemRead, StockAdjustment, StockRead
from app.modules.admin.service import audit

router = APIRouter(prefix="/seller/inventory", tags=["Inventory"])


@router.get("/shops/{shop_id}/low-stock", response_model=list[LowStockItemRead])
def list_low_stock(
    shop_id: UUID,
    db: DB,
    user: CurrentUser,
    threshold: int = Query(default=5, ge=0, le=1000),
    limit: int = Query(default=20, ge=1, le=100),
):
    ensure_shop_access(db, user, shop_id)
    available_expr = Inventory.quantity_on_hand - Inventory.quantity_reserved
    rows = db.execute(
        select(
            Product.id.label("product_id"),
            Product.name.label("product_name"),
            Product.status.label("product_status"),
            ProductVariant.id.label("variant_id"),
            ProductVariant.sku.label("sku"),
            ProductVariant.attributes.label("attributes"),
            ProductVariant.price.label("price"),
            Inventory.quantity_on_hand.label("quantity_on_hand"),
            Inventory.quantity_reserved.label("quantity_reserved"),
            available_expr.label("available_quantity"),
        )
        .join(ProductVariant, ProductVariant.product_id == Product.id)
        .join(Inventory, Inventory.variant_id == ProductVariant.id)
        .where(
            Product.shop_id == shop_id,
            ProductVariant.is_active.is_(True),
            available_expr <= threshold,
        )
        .order_by(available_expr.asc(), Product.name.asc(), ProductVariant.sku.asc())
        .limit(limit)
    ).mappings().all()
    return [
        LowStockItemRead(
            product_id=row["product_id"],
            product_name=row["product_name"],
            product_status=row["product_status"],
            variant_id=row["variant_id"],
            sku=row["sku"],
            attributes={
                str(k): str(v) for k, v in (row["attributes"] or {}).items()
            },
            price=row["price"],
            quantity_on_hand=int(row["quantity_on_hand"]),
            quantity_reserved=int(row["quantity_reserved"]),
            available_quantity=int(row["available_quantity"]),
        )
        for row in rows
    ]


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
    movement = InventoryMovement(
        variant_id=variant_id, quantity_delta=payload.delta, movement_type="ADJUSTMENT"
    )
    db.add(movement)
    db.flush()
    audit(db, user, "inventory.adjusted", "inventory_movement", movement.id, {
        "variant_id": str(variant_id), "shop_id": str(product.shop_id),
        "delta": payload.delta, "reason": payload.reason,
    })
    db.commit()
    db.refresh(stock)
    return stock
