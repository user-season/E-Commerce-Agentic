from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.errors import conflict, not_found
from app.modules.carts.models import Cart, CartItem
from app.modules.carts.schemas import CartLine, CartRead
from app.modules.catalog.models import Product, ProductImage, ProductVariant, Category
from app.modules.inventory.models import Inventory
from app.modules.sellers.seller_models import Shop
from app.modules.users.user_models import User


def get_or_create_cart(db: Session, user: User) -> Cart:
    cart = db.scalar(select(Cart).where(Cart.user_id == user.id))
    if not cart:
        cart = Cart(user_id=user.id)
        db.add(cart)
        db.flush()
    return cart


def view_cart(db: Session, user: User) -> CartRead:
    cart = get_or_create_cart(db, user)
    items = db.scalars(select(CartItem).where(CartItem.cart_id == cart.id)).all()
    lines = []
    for item in items:
        variant = db.get(ProductVariant, item.variant_id)
        product = db.get(Product, variant.product_id)
        shop = db.get(Shop, product.shop_id)
        stock = db.scalar(select(Inventory).where(Inventory.variant_id == variant.id))
        image = db.scalar(
            select(ProductImage)
            .where(ProductImage.product_id == product.id)
            .order_by(ProductImage.sort_order, ProductImage.id)
            .limit(1)
        )
        available = max(0, (stock.quantity_on_hand - stock.quantity_reserved) if stock else 0)
        lines.append(CartLine(
            id=item.id, variant_id=variant.id, quantity=item.quantity,
            unit_price=variant.price, subtotal=variant.price * item.quantity,
            product_id=product.id, product_slug=product.slug, product_name=product.name,
            shop_id=shop.id, shop_name=shop.name, sku=variant.sku,
            attributes=dict(variant.attributes or {}), available_quantity=available,
            image_url=image.url if image else None,
        ))
    db.commit()
    return CartRead(items=lines, total=sum((line.subtotal for line in lines), Decimal("0")))


def add_item(db: Session, user: User, variant_id, quantity: int):
    variant = db.get(ProductVariant, variant_id)
    if not variant or not variant.is_active:
        raise not_found("Variant")
    product = db.get(Product, variant.product_id)
    shop = db.get(Shop, product.shop_id)
    category = db.get(Category, product.category_id)
    if (product.status != "approved" or shop.status != "active" or shop.is_on_vacation
            or not category or not category.is_active):
        raise conflict("Product is not available")
    cart = get_or_create_cart(db, user)
    item = db.scalar(select(CartItem).where(CartItem.cart_id == cart.id, CartItem.variant_id == variant_id))
    if item:
        if item.quantity + quantity > 100:
            raise conflict("Maximum quantity per cart line is 100")
        item.quantity += quantity
    else:
        item = CartItem(cart_id=cart.id, variant_id=variant_id, quantity=quantity)
        db.add(item)
    db.commit()
    return item
