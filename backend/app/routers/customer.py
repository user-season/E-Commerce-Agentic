import hashlib
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from psycopg2.extras import Json

from ..db import transaction
from ..dependencies import get_current_user
from ..events import publish_order_events
from ..schemas import (
    AddressRequest,
    CartItemRequest,
    CartQuantityRequest,
    CheckoutRequest,
    GuestCartMergeRequest,
    GuestCheckoutRequest,
    MessageRequest,
    ReturnRequest,
    ReviewRequest,
    VoucherValidationRequest,
)
from ..utils import audit, json_ready


router = APIRouter(prefix="/api/v1", tags=["Customer"])


def _cart_payload(cursor, user_id: int) -> dict:
    cursor.execute("INSERT INTO carts(user_id) VALUES (%s) ON CONFLICT DO NOTHING", (user_id,))
    cursor.execute(
        """
        SELECT ci.id, ci.quantity, v.id AS variant_id, v.public_id AS variant_public_id,
               v.title AS variant_name, v.price, v.compare_at_price,
               GREATEST(v.stock_quantity - v.reserved_quantity, 0) AS available_stock,
               p.public_id AS product_id, p.name AS product_name, p.slug,
               s.id AS store_id, s.name AS store_name,
               (SELECT pi.url FROM product_images pi WHERE pi.product_id = p.id ORDER BY pi.sort_order, pi.id LIMIT 1) AS image_url
        FROM carts c
        JOIN cart_items ci ON ci.cart_id = c.id
        JOIN product_variants v ON v.id = ci.variant_id
        JOIN products p ON p.id = v.product_id
        JOIN stores s ON s.id = p.store_id
        WHERE c.user_id = %s
        ORDER BY ci.created_at DESC
        """,
        (user_id,),
    )
    items = [dict(row) for row in cursor.fetchall()]
    subtotal = sum(Decimal(str(item["price"])) * item["quantity"] for item in items)
    return json_ready({"items": items, "summary": {"item_count": sum(item["quantity"] for item in items), "subtotal": subtotal}})


def _guest_cart_payload(cursor, guest_cart_id: int, token: str) -> dict:
    cursor.execute(
        """
        SELECT gci.id, gci.quantity, v.id AS variant_id, v.public_id AS variant_public_id,
               v.title AS variant_name, v.price, v.compare_at_price,
               GREATEST(v.stock_quantity - v.reserved_quantity, 0) AS available_stock,
               p.public_id AS product_id, p.name AS product_name, p.slug,
               s.id AS store_id, s.name AS store_name,
               (SELECT pi.url FROM product_images pi WHERE pi.product_id = p.id ORDER BY pi.sort_order, pi.id LIMIT 1) AS image_url
        FROM guest_cart_items gci
        JOIN product_variants v ON v.id = gci.variant_id
        JOIN products p ON p.id = v.product_id
        JOIN stores s ON s.id = p.store_id
        WHERE gci.guest_cart_id = %s
        ORDER BY gci.created_at DESC
        """,
        (guest_cart_id,),
    )
    items = [dict(row) for row in cursor.fetchall()]
    subtotal = sum(Decimal(str(item["price"])) * item["quantity"] for item in items)
    return json_ready({
        "guest_token": token,
        "items": items,
        "summary": {"item_count": sum(item["quantity"] for item in items), "subtotal": subtotal},
    })


def _ensure_guest_cart(cursor, guest_token: str | None) -> dict:
    cursor.execute("DELETE FROM guest_carts WHERE expires_at < NOW()")
    if guest_token:
        cursor.execute(
            """
            UPDATE guest_carts
            SET expires_at = NOW() + INTERVAL '30 days', updated_at = NOW()
            WHERE token::text = %s
            RETURNING id, token::text AS token
            """,
            (guest_token,),
        )
        cart = cursor.fetchone()
        if cart:
            return dict(cart)
    cursor.execute("INSERT INTO guest_carts DEFAULT VALUES RETURNING id, token::text AS token")
    return dict(cursor.fetchone())


def _address_dict(row: dict) -> dict:
    return {
        "receiver_name": row["receiver_name"],
        "phone": row["phone"],
        "address_line": row["address_line"],
        "ward": row.get("ward"),
        "district": row.get("district"),
        "city": row["city"],
        "postal_code": row.get("postal_code"),
    }


def _calculate_discount(cursor, store_id: int, code: str | None, subtotal: Decimal) -> tuple[int | None, Decimal]:
    if not code:
        return None, Decimal("0")
    cursor.execute(
        """
        SELECT * FROM vouchers
        WHERE UPPER(code) = UPPER(%s)
          AND (store_id = %s OR store_id IS NULL)
          AND is_active = TRUE
          AND starts_at <= NOW() AND ends_at > NOW()
          AND (usage_limit IS NULL OR used_count < usage_limit)
        ORDER BY store_id NULLS LAST
        LIMIT 1 FOR UPDATE
        """,
        (code, store_id),
    )
    voucher = cursor.fetchone()
    if not voucher or subtotal < voucher["min_order_value"]:
        return None, Decimal("0")
    if voucher["discount_type"] == "percent":
        discount = subtotal * voucher["discount_value"] / Decimal("100")
    else:
        discount = voucher["discount_value"]
    if voucher["max_discount"] is not None:
        discount = min(discount, voucher["max_discount"])
    return voucher["id"], min(discount, subtotal)


def _variant_for_cart(cursor, variant_id: int) -> dict:
    cursor.execute(
        """
        SELECT v.stock_quantity - v.reserved_quantity AS available, p.status, s.status AS store_status
        FROM product_variants v JOIN products p ON p.id=v.product_id JOIN stores s ON s.id=p.store_id
        WHERE v.id=%s AND v.is_active
        """,
        (variant_id,),
    )
    variant = cursor.fetchone()
    if not variant or variant["status"] != "active" or variant["store_status"] != "approved":
        raise HTTPException(status_code=404, detail="Product is not available")
    return dict(variant)


def _create_orders(cursor, *, user_id: int | None, user_reference: str, address: dict, payment_method: str,
                   shipping_method: str, note: str, items: list[dict], voucher_code: str | None,
                   idempotency_key: str | None) -> list[dict]:
    grouped: dict[int, list[dict]] = defaultdict(list)
    for item in items:
        grouped[item["store_id"]].append(item)

    created_orders = []
    for index, (store_id, store_items) in enumerate(grouped.items()):
        subtotal = sum(Decimal(str(item["price"])) * item["quantity"] for item in store_items)
        voucher_id, discount = _calculate_discount(cursor, store_id, voucher_code, subtotal)
        base_shipping = {"economy": Decimal("20000"), "standard": Decimal("30000"), "express": Decimal("55000")}[shipping_method]
        shipping_fee = Decimal("0") if subtotal >= Decimal("1000000") and shipping_method != "express" else base_shipping
        total = subtotal - discount + shipping_fee
        order_number = f"ORD-{datetime.now(timezone.utc):%Y%m%d}-{uuid4().hex[:8].upper()}"
        scoped_key = f"{idempotency_key}:{index}" if idempotency_key else None
        cursor.execute(
            """
            INSERT INTO orders(
                order_number, user_id, store_id, voucher_id, idempotency_key,
                payment_method, shipping_method, subtotal, discount_amount, shipping_fee,
                total_amount, shipping_address, customer_note
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id, public_id, order_number, store_id, status, payment_method,
                      payment_status, subtotal, discount_amount, shipping_fee,
                      total_amount, shipping_address, placed_at
            """,
            (
                order_number, user_id, store_id, voucher_id, scoped_key,
                payment_method, shipping_method, subtotal, discount, shipping_fee, total,
                Json(address), note,
            ),
        )
        order = dict(cursor.fetchone())

        event_items = []
        for item in store_items:
            line_total = Decimal(str(item["price"])) * item["quantity"]
            cursor.execute(
                """
                INSERT INTO order_items(
                    order_id, product_id, variant_id, product_name, variant_name,
                    sku, image_url, unit_price, quantity, line_total
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    order["id"], item["product_id"], item["variant_id"], item["product_name"],
                    item["variant_name"], item["sku"], item.get("image_url"), item["price"],
                    item["quantity"], line_total,
                ),
            )
            cursor.execute(
                """
                UPDATE product_variants
                SET stock_quantity = stock_quantity - %s, updated_at = NOW()
                WHERE id = %s
                """,
                (item["quantity"], item["variant_id"]),
            )
            event_items.append({**item, "unit_price": item["price"], "line_total": line_total})

        cursor.execute(
            """
            INSERT INTO order_status_history(order_id, to_status, changed_by, note)
            VALUES (%s, 'pending_confirmation', %s, 'Đơn hàng được tạo')
            """,
            (order["id"], user_id),
        )
        if voucher_id:
            cursor.execute("UPDATE vouchers SET used_count = used_count + 1 WHERE id = %s", (voucher_id,))
        if user_id:
            cursor.execute(
                """
                INSERT INTO notifications(user_id, type, title, body, data)
                VALUES (%s, 'order_created', 'Đặt hàng thành công', %s, %s)
                """,
                (user_id, f"Đơn {order_number} đã được tiếp nhận.", Json({"order_id": str(order["public_id"])})),
            )
        order["event_items"] = event_items
        order["user_reference"] = user_reference
        created_orders.append(order)

    return created_orders


@router.get("/addresses")
def list_addresses(user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute("SELECT * FROM addresses WHERE user_id = %s ORDER BY is_default DESC, id DESC", (user["id"],))
        return json_ready(cursor.fetchall())


@router.post("/addresses", status_code=201)
def create_address(payload: AddressRequest, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        if payload.is_default:
            cursor.execute("UPDATE addresses SET is_default = FALSE WHERE user_id = %s", (user["id"],))
        cursor.execute(
            """
            INSERT INTO addresses(user_id, label, receiver_name, phone, address_line, ward, district, city, postal_code, is_default)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING *
            """,
            (user["id"], payload.label, payload.receiver_name, payload.phone, payload.address_line,
             payload.ward, payload.district, payload.city, payload.postal_code, payload.is_default),
        )
        row = cursor.fetchone()
        return json_ready(row)


@router.put("/addresses/{address_id}")
def update_address(address_id: int, payload: AddressRequest, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        if payload.is_default:
            cursor.execute("UPDATE addresses SET is_default = FALSE WHERE user_id = %s", (user["id"],))
        cursor.execute(
            """
            UPDATE addresses SET label=%s, receiver_name=%s, phone=%s, address_line=%s,
                ward=%s, district=%s, city=%s, postal_code=%s, is_default=%s, updated_at=NOW()
            WHERE id=%s AND user_id=%s RETURNING *
            """,
            (payload.label, payload.receiver_name, payload.phone, payload.address_line, payload.ward,
             payload.district, payload.city, payload.postal_code, payload.is_default, address_id, user["id"]),
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy địa chỉ")
        return json_ready(row)


@router.delete("/addresses/{address_id}", status_code=204)
def delete_address(address_id: int, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute("DELETE FROM addresses WHERE id=%s AND user_id=%s RETURNING id", (address_id, user["id"]))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Không tìm thấy địa chỉ")


@router.get("/cart")
def get_cart(user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        return _cart_payload(cursor, user["id"])


@router.get("/guest/cart")
def get_guest_cart(x_guest_token: str | None = Header(default=None, alias="X-Guest-Token")):
    with transaction() as cursor:
        cart = _ensure_guest_cart(cursor, x_guest_token)
        return _guest_cart_payload(cursor, cart["id"], cart["token"])


@router.post("/guest/cart/items", status_code=201)
def add_guest_cart_item(payload: CartItemRequest, x_guest_token: str | None = Header(default=None, alias="X-Guest-Token")):
    with transaction() as cursor:
        cart = _ensure_guest_cart(cursor, x_guest_token)
        variant = _variant_for_cart(cursor, payload.variant_id)
        cursor.execute(
            "SELECT quantity FROM guest_cart_items WHERE guest_cart_id=%s AND variant_id=%s",
            (cart["id"], payload.variant_id),
        )
        current = cursor.fetchone()
        requested = payload.quantity + (current["quantity"] if current else 0)
        if requested > variant["available"]:
            raise HTTPException(status_code=409, detail="Quantity exceeds available stock")
        cursor.execute(
            """
            INSERT INTO guest_cart_items(guest_cart_id, variant_id, quantity) VALUES (%s, %s, %s)
            ON CONFLICT(guest_cart_id, variant_id) DO UPDATE SET quantity=EXCLUDED.quantity, updated_at=NOW()
            """,
            (cart["id"], payload.variant_id, requested),
        )
        return _guest_cart_payload(cursor, cart["id"], cart["token"])


@router.patch("/guest/cart/items/{item_id}")
def update_guest_cart_item(item_id: int, payload: CartQuantityRequest, x_guest_token: str | None = Header(default=None, alias="X-Guest-Token")):
    with transaction() as cursor:
        cart = _ensure_guest_cart(cursor, x_guest_token)
        cursor.execute(
            """
            SELECT gci.id, v.stock_quantity-v.reserved_quantity AS available
            FROM guest_cart_items gci JOIN product_variants v ON v.id=gci.variant_id
            WHERE gci.id=%s AND gci.guest_cart_id=%s
            """,
            (item_id, cart["id"]),
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Cart item not found")
        if payload.quantity > row["available"]:
            raise HTTPException(status_code=409, detail="Quantity exceeds available stock")
        cursor.execute("UPDATE guest_cart_items SET quantity=%s, updated_at=NOW() WHERE id=%s", (payload.quantity, item_id))
        return _guest_cart_payload(cursor, cart["id"], cart["token"])


@router.delete("/guest/cart/items/{item_id}", status_code=204)
def delete_guest_cart_item(item_id: int, x_guest_token: str | None = Header(default=None, alias="X-Guest-Token")):
    with transaction() as cursor:
        cart = _ensure_guest_cart(cursor, x_guest_token)
        cursor.execute("DELETE FROM guest_cart_items WHERE id=%s AND guest_cart_id=%s RETURNING id", (item_id, cart["id"]))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Cart item not found")


@router.post("/guest/cart/merge")
def merge_guest_cart(payload: GuestCartMergeRequest, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute("SELECT id FROM guest_carts WHERE token::text=%s AND expires_at > NOW()", (payload.guest_token,))
        guest_cart = cursor.fetchone()
        if not guest_cart:
            return _cart_payload(cursor, user["id"])
        cursor.execute("INSERT INTO carts(user_id) VALUES (%s) ON CONFLICT DO NOTHING", (user["id"],))
        cursor.execute("SELECT id FROM carts WHERE user_id=%s", (user["id"],))
        cart_id = cursor.fetchone()["id"]
        cursor.execute("SELECT variant_id, quantity FROM guest_cart_items WHERE guest_cart_id=%s", (guest_cart["id"],))
        for item in cursor.fetchall():
            variant = _variant_for_cart(cursor, item["variant_id"])
            cursor.execute("SELECT quantity FROM cart_items WHERE cart_id=%s AND variant_id=%s", (cart_id, item["variant_id"]))
            current = cursor.fetchone()
            requested = min(item["quantity"] + (current["quantity"] if current else 0), variant["available"])
            if requested <= 0:
                continue
            cursor.execute(
                """
                INSERT INTO cart_items(cart_id, variant_id, quantity) VALUES (%s, %s, %s)
                ON CONFLICT(cart_id, variant_id) DO UPDATE SET quantity=EXCLUDED.quantity, updated_at=NOW()
                """,
                (cart_id, item["variant_id"], requested),
            )
        cursor.execute("DELETE FROM guest_carts WHERE id=%s", (guest_cart["id"],))
        return _cart_payload(cursor, user["id"])


@router.post("/cart/items", status_code=201)
def add_cart_item(payload: CartItemRequest, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        variant = _variant_for_cart(cursor, payload.variant_id)
        if not variant or variant["status"] != "active" or variant["store_status"] != "approved":
            raise HTTPException(status_code=404, detail="Sản phẩm không khả dụng")
        cursor.execute("INSERT INTO carts(user_id) VALUES (%s) ON CONFLICT DO NOTHING", (user["id"],))
        cursor.execute("SELECT id FROM carts WHERE user_id=%s", (user["id"],))
        cart_id = cursor.fetchone()["id"]
        cursor.execute("SELECT quantity FROM cart_items WHERE cart_id=%s AND variant_id=%s", (cart_id, payload.variant_id))
        current = cursor.fetchone()
        requested = payload.quantity + (current["quantity"] if current else 0)
        if requested > variant["available"]:
            raise HTTPException(status_code=409, detail="Số lượng vượt quá tồn kho")
        cursor.execute(
            """
            INSERT INTO cart_items(cart_id, variant_id, quantity) VALUES (%s, %s, %s)
            ON CONFLICT(cart_id, variant_id) DO UPDATE SET quantity=EXCLUDED.quantity, updated_at=NOW()
            """,
            (cart_id, payload.variant_id, requested),
        )
        return _cart_payload(cursor, user["id"])


@router.patch("/cart/items/{item_id}")
def update_cart_item(item_id: int, payload: CartQuantityRequest, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT ci.id, v.stock_quantity-v.reserved_quantity AS available
            FROM cart_items ci JOIN carts c ON c.id=ci.cart_id JOIN product_variants v ON v.id=ci.variant_id
            WHERE ci.id=%s AND c.user_id=%s
            """,
            (item_id, user["id"]),
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm trong giỏ")
        if payload.quantity > row["available"]:
            raise HTTPException(status_code=409, detail="Số lượng vượt quá tồn kho")
        cursor.execute("UPDATE cart_items SET quantity=%s, updated_at=NOW() WHERE id=%s", (payload.quantity, item_id))
        return _cart_payload(cursor, user["id"])


@router.delete("/cart/items/{item_id}", status_code=204)
def delete_cart_item(item_id: int, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute(
            "DELETE FROM cart_items USING carts WHERE cart_items.cart_id=carts.id AND cart_items.id=%s AND carts.user_id=%s RETURNING cart_items.id",
            (item_id, user["id"]),
        )
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm trong giỏ")


@router.get("/wishlist")
def get_wishlist(user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT p.public_id AS id, p.name, p.slug, p.rating_avg,
                   MIN(v.price) AS min_price,
                   (SELECT url FROM product_images WHERE product_id=p.id ORDER BY sort_order, id LIMIT 1) AS image_url
            FROM wishlists w JOIN products p ON p.id=w.product_id JOIN product_variants v ON v.product_id=p.id
            WHERE w.user_id=%s GROUP BY p.id, w.created_at ORDER BY w.created_at DESC
            """,
            (user["id"],),
        )
        return json_ready(cursor.fetchall())


@router.put("/wishlist/{product_id}", status_code=204)
def add_wishlist(product_id: str, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute("SELECT id FROM products WHERE public_id::text=%s AND status='active'", (product_id,))
        product = cursor.fetchone()
        if not product:
            raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm")
        cursor.execute("INSERT INTO wishlists(user_id, product_id) VALUES (%s,%s) ON CONFLICT DO NOTHING", (user["id"], product["id"]))


@router.delete("/wishlist/{product_id}", status_code=204)
def remove_wishlist(product_id: str, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute("DELETE FROM wishlists USING products WHERE wishlists.product_id=products.id AND wishlists.user_id=%s AND products.public_id::text=%s", (user["id"], product_id))


@router.post("/checkout", status_code=201)
def checkout(payload: CheckoutRequest, user: dict = Depends(get_current_user)):
    created_orders = []
    with transaction() as cursor:
        cursor.execute(
            "SELECT * FROM orders WHERE user_id=%s AND idempotency_key LIKE %s ORDER BY id",
            (user["id"], f"{payload.idempotency_key}:%"),
        )
        existing = cursor.fetchall()
        if existing:
            return json_ready({"orders": existing, "idempotent_replay": True})
        cursor.execute("SELECT * FROM addresses WHERE id=%s AND user_id=%s", (payload.address_id, user["id"]))
        address = cursor.fetchone()
        if not address:
            raise HTTPException(status_code=404, detail="Không tìm thấy địa chỉ giao hàng")
        cursor.execute(
            """
            SELECT ci.quantity, v.id AS variant_id, v.sku, v.title AS variant_name, v.price,
                   v.stock_quantity-v.reserved_quantity AS available,
                   p.id AS product_id, p.public_id AS product_public_id, p.name AS product_name,
                   c.slug AS category_slug, p.store_id,
                   (SELECT url FROM product_images WHERE product_id=p.id ORDER BY sort_order, id LIMIT 1) AS image_url
            FROM carts ca JOIN cart_items ci ON ci.cart_id=ca.id
            JOIN product_variants v ON v.id=ci.variant_id
            JOIN products p ON p.id=v.product_id JOIN categories c ON c.id=p.category_id
            JOIN stores s ON s.id=p.store_id
            WHERE ca.user_id=%s AND p.status='active' AND s.status='approved'
            FOR UPDATE OF v
            """,
            (user["id"],),
        )
        items = [dict(row) for row in cursor.fetchall()]
        if not items:
            raise HTTPException(status_code=400, detail="Giỏ hàng đang trống")
        for item in items:
            if item["quantity"] > item["available"]:
                raise HTTPException(status_code=409, detail=f"{item['product_name']} không đủ tồn kho")
        created_orders = _create_orders(
            cursor, user_id=user["id"], user_reference=str(user["public_id"]), address=_address_dict(address),
            payment_method=payload.payment_method, shipping_method=payload.shipping_method,
            note=payload.customer_note, items=items,
            voucher_code=payload.voucher_code, idempotency_key=payload.idempotency_key,
        )
        cursor.execute("DELETE FROM cart_items USING carts WHERE cart_items.cart_id=carts.id AND carts.user_id=%s", (user["id"],))
        audit(cursor, user["id"], "checkout.completed", "order", created_orders[0]["public_id"], {"order_count": len(created_orders)})

    for order in created_orders:
        publish_order_events(order, order.pop("event_items"), order.pop("user_reference"))
    return json_ready({"orders": created_orders, "idempotent_replay": False})


@router.post("/checkout/guest", status_code=201)
def guest_checkout(payload: GuestCheckoutRequest, x_guest_token: str | None = Header(default=None, alias="X-Guest-Token")):
    created_orders = []
    with transaction() as cursor:
        variant_ids = [item.variant_id for item in payload.items]
        quantities = {item.variant_id: item.quantity for item in payload.items}
        cursor.execute(
            """
            SELECT v.id AS variant_id, v.sku, v.title AS variant_name, v.price,
                   v.stock_quantity-v.reserved_quantity AS available,
                   p.id AS product_id, p.public_id AS product_public_id, p.name AS product_name,
                   c.slug AS category_slug, p.store_id,
                   (SELECT url FROM product_images WHERE product_id=p.id ORDER BY sort_order, id LIMIT 1) AS image_url
            FROM product_variants v JOIN products p ON p.id=v.product_id
            JOIN categories c ON c.id=p.category_id JOIN stores s ON s.id=p.store_id
            WHERE v.id=ANY(%s) AND v.is_active AND p.status='active' AND s.status='approved'
            FOR UPDATE OF v
            """,
            (variant_ids,),
        )
        items = []
        for row in cursor.fetchall():
            item = dict(row)
            item["quantity"] = quantities[item["variant_id"]]
            if item["quantity"] > item["available"]:
                raise HTTPException(status_code=409, detail=f"{item['product_name']} không đủ tồn kho")
            items.append(item)
        if len(items) != len(set(variant_ids)):
            raise HTTPException(status_code=404, detail="Một số sản phẩm không còn khả dụng")
        guest_ref = "guest_" + hashlib.sha256(payload.email.lower().encode()).hexdigest()[:16]
        created_orders = _create_orders(
            cursor, user_id=None, user_reference=guest_ref, address=payload.address.model_dump(),
            payment_method=payload.payment_method, shipping_method=payload.shipping_method,
            note=payload.customer_note, items=items,
            voucher_code=None, idempotency_key=None,
        )
    for order in created_orders:
        publish_order_events(order, order.pop("event_items"), order.pop("user_reference"))
    if x_guest_token:
        with transaction() as cursor:
            cursor.execute("DELETE FROM guest_carts WHERE token::text=%s", (x_guest_token,))
    return json_ready({"orders": created_orders})


@router.get("/orders")
def list_orders(status_filter: str | None = Query(default=None, alias="status"), user: dict = Depends(get_current_user)):
    params = [user["id"]]
    where = "o.user_id=%s"
    if status_filter:
        where += " AND o.status=%s"
        params.append(status_filter)
    with transaction() as cursor:
        cursor.execute(
            f"""
            SELECT o.public_id AS id, o.order_number, o.status, o.payment_method, o.payment_status,
                   o.total_amount, o.placed_at, s.name AS store_name,
                   COUNT(oi.id) AS item_count,
                   (SELECT image_url FROM order_items WHERE order_id=o.id ORDER BY id LIMIT 1) AS image_url
            FROM orders o JOIN stores s ON s.id=o.store_id LEFT JOIN order_items oi ON oi.order_id=o.id
            WHERE {where} GROUP BY o.id, s.id ORDER BY o.placed_at DESC
            """,
            tuple(params),
        )
        return json_ready(cursor.fetchall())


@router.get("/shipping/options")
def shipping_options():
    return [
        {"id": "economy", "name": "Tiết kiệm", "fee": 20000, "eta_days": "4-6"},
        {"id": "standard", "name": "Tiêu chuẩn", "fee": 30000, "eta_days": "2-4"},
        {"id": "express", "name": "Hỏa tốc", "fee": 55000, "eta_days": "1-2"},
    ]


@router.get("/orders/{order_id}")
def order_detail(order_id: str, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT o.*, o.public_id AS public_order_id, s.name AS store_name
            FROM orders o JOIN stores s ON s.id=o.store_id
            WHERE o.public_id::text=%s AND o.user_id=%s
            """,
            (order_id, user["id"]),
        )
        order = cursor.fetchone()
        if not order:
            raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng")
        cursor.execute(
            """
            SELECT oi.*, p.public_id AS product_public_id,
                   EXISTS(SELECT 1 FROM reviews r WHERE r.order_item_id=oi.id) AS reviewed
            FROM order_items oi
            JOIN products p ON p.id=oi.product_id
            WHERE oi.order_id=%s
            ORDER BY oi.id
            """,
            (order["id"],),
        )
        items = cursor.fetchall()
        cursor.execute("SELECT from_status, to_status, note, created_at FROM order_status_history WHERE order_id=%s ORDER BY id", (order["id"],))
        history = cursor.fetchall()
        return json_ready({"order": order, "items": items, "history": history})


@router.get("/orders/{order_id}/tracking")
def order_tracking(order_id: str, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT o.id AS internal_id,o.public_id AS id,o.order_number,o.status,o.payment_status,
                   o.shipping_method,o.tracking_number,o.carrier,o.placed_at,o.updated_at,
                   s.name AS store_name
            FROM orders o JOIN stores s ON s.id=o.store_id
            WHERE o.public_id::text=%s AND o.user_id=%s
            """,
            (order_id, user["id"]),
        )
        order = cursor.fetchone()
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        cursor.execute(
            """
            SELECT from_status,to_status,note,created_at
            FROM order_status_history
            WHERE order_id=%s
            ORDER BY id
            """,
            (order["internal_id"],),
        )
        result = dict(order)
        result.pop("internal_id", None)
        return json_ready({"order": result, "timeline": cursor.fetchall()})


@router.post("/orders/{order_id}/payment")
def confirm_payment(order_id: str, payload: dict, user: dict = Depends(get_current_user)):
    payment_status = payload.get("status")
    if payment_status not in {"paid", "failed"}:
        raise HTTPException(status_code=422, detail="Invalid payment status")
    with transaction() as cursor:
        cursor.execute("SELECT * FROM orders WHERE public_id::text=%s AND user_id=%s FOR UPDATE", (order_id, user["id"]))
        order = cursor.fetchone()
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        if order["payment_method"] == "cod":
            raise HTTPException(status_code=409, detail="COD orders are paid on delivery")
        cursor.execute(
            "UPDATE orders SET payment_status=%s,updated_at=NOW() WHERE id=%s RETURNING public_id AS id,payment_status",
            (payment_status, order["id"]),
        )
        audit(cursor, user["id"], "order.payment_updated", "order", order_id, {"status": payment_status})
        return json_ready(cursor.fetchone())


@router.post("/vouchers/validate")
def validate_voucher(payload: VoucherValidationRequest, user: dict = Depends(get_current_user)):
    subtotal = Decimal(str(payload.subtotal))
    with transaction() as cursor:
        voucher_id, discount = _calculate_discount(cursor, payload.store_id, payload.code, subtotal)
        return json_ready({
            "valid": voucher_id is not None,
            "discount_amount": discount,
            "subtotal": subtotal,
            "payable": subtotal - discount,
        })


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: str, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute("SELECT * FROM orders WHERE public_id::text=%s AND user_id=%s FOR UPDATE", (order_id, user["id"]))
        order = cursor.fetchone()
        if not order:
            raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng")
        if order["status"] not in {"pending_confirmation", "confirmed"}:
            raise HTTPException(status_code=409, detail="Đơn hàng không thể hủy ở trạng thái hiện tại")
        cursor.execute("SELECT variant_id, quantity FROM order_items WHERE order_id=%s", (order["id"],))
        for item in cursor.fetchall():
            cursor.execute("UPDATE product_variants SET stock_quantity=stock_quantity+%s WHERE id=%s", (item["quantity"], item["variant_id"]))
        cursor.execute("UPDATE orders SET status='cancelled', cancelled_at=NOW(), updated_at=NOW() WHERE id=%s", (order["id"],))
        cursor.execute("INSERT INTO order_status_history(order_id,from_status,to_status,changed_by,note) VALUES (%s,%s,'cancelled',%s,'Khách hàng hủy đơn')", (order["id"], order["status"], user["id"]))
        audit(cursor, user["id"], "order.cancelled", "order", order_id)
        return {"status": "cancelled"}


@router.post("/products/{product_id}/reviews", status_code=201)
def create_review(product_id: str, payload: ReviewRequest, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT oi.id, oi.product_id FROM order_items oi JOIN orders o ON o.id=oi.order_id JOIN products p ON p.id=oi.product_id
            WHERE oi.id=%s AND p.public_id::text=%s AND o.user_id=%s AND o.status='delivered'
            """,
            (payload.order_item_id, product_id, user["id"]),
        )
        item = cursor.fetchone()
        if not item:
            raise HTTPException(status_code=403, detail="Chỉ có thể đánh giá sản phẩm đã nhận")
        try:
            cursor.execute(
                """
                INSERT INTO reviews(user_id,product_id,order_item_id,rating,title,content,media_urls)
                VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id
                """,
                (user["id"], item["product_id"], payload.order_item_id, payload.rating, payload.title, payload.content, Json(payload.media_urls)),
            )
        except Exception as exc:
            raise HTTPException(status_code=409, detail="Sản phẩm trong đơn này đã được đánh giá") from exc
        cursor.execute(
            """
            UPDATE products SET rating_avg=(SELECT AVG(rating) FROM reviews WHERE product_id=%s AND status='published'),
                rating_count=(SELECT COUNT(*) FROM reviews WHERE product_id=%s AND status='published') WHERE id=%s
            """,
            (item["product_id"], item["product_id"], item["product_id"]),
        )
        return {"status": "published"}


@router.post("/orders/{order_id}/returns", status_code=201)
def request_return(order_id: str, payload: ReturnRequest, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute("SELECT id FROM orders WHERE public_id::text=%s AND user_id=%s AND status='delivered'", (order_id, user["id"]))
        order = cursor.fetchone()
        if not order:
            raise HTTPException(status_code=409, detail="Chỉ có thể trả đơn đã giao")
        cursor.execute(
            """
            INSERT INTO return_requests(order_id,user_id,reason,description,evidence_urls)
            VALUES (%s,%s,%s,%s,%s) RETURNING public_id,status,created_at
            """,
            (order["id"], user["id"], payload.reason, payload.description, Json(payload.evidence_urls)),
        )
        cursor.execute("UPDATE orders SET status='return_requested',updated_at=NOW() WHERE id=%s", (order["id"],))
        return json_ready(cursor.fetchone())


@router.get("/notifications")
def notifications(user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute("SELECT * FROM notifications WHERE user_id=%s ORDER BY created_at DESC LIMIT 100", (user["id"],))
        return json_ready(cursor.fetchall())


@router.post("/notifications/{notification_id}/read", status_code=204)
def mark_notification_read(notification_id: int, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute("UPDATE notifications SET read_at=COALESCE(read_at,NOW()) WHERE id=%s AND user_id=%s", (notification_id, user["id"]))


@router.post("/stores/{store_slug}/conversations", status_code=201)
def open_conversation(store_slug: str, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute("SELECT id FROM stores WHERE slug=%s AND status='approved'", (store_slug,))
        store = cursor.fetchone()
        if not store:
            raise HTTPException(status_code=404, detail="Không tìm thấy gian hàng")
        cursor.execute(
            """
            INSERT INTO conversations(customer_id,store_id) VALUES (%s,%s)
            ON CONFLICT(customer_id,store_id) DO UPDATE SET updated_at=NOW()
            RETURNING public_id
            """,
            (user["id"], store["id"]),
        )
        return json_ready(cursor.fetchone())


@router.get("/conversations")
def list_conversations(user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT c.public_id AS id,c.updated_at,s.name AS store_name,u.full_name AS customer_name,
                   (SELECT content FROM messages WHERE conversation_id=c.id ORDER BY created_at DESC LIMIT 1) AS last_message
            FROM conversations c JOIN stores s ON s.id=c.store_id JOIN users u ON u.id=c.customer_id
            WHERE c.customer_id=%s OR s.owner_id=%s ORDER BY c.updated_at DESC
            """,
            (user["id"], user["id"]),
        )
        return json_ready(cursor.fetchall())


@router.get("/conversations/{conversation_id}/messages")
def conversation_messages(conversation_id: str, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT c.id FROM conversations c JOIN stores s ON s.id=c.store_id
            WHERE c.public_id::text=%s AND (c.customer_id=%s OR s.owner_id=%s)
            """,
            (conversation_id, user["id"], user["id"]),
        )
        conversation = cursor.fetchone()
        if not conversation:
            raise HTTPException(status_code=404, detail="Không tìm thấy cuộc trò chuyện")
        cursor.execute(
            """
            SELECT m.id,m.content,m.created_at,m.read_at,u.public_id AS sender_id,u.full_name AS sender_name
            FROM messages m JOIN users u ON u.id=m.sender_id
            WHERE m.conversation_id=%s ORDER BY m.created_at LIMIT 300
            """,
            (conversation["id"],),
        )
        messages = cursor.fetchall()
        cursor.execute("UPDATE messages SET read_at=NOW() WHERE conversation_id=%s AND sender_id<>%s AND read_at IS NULL", (conversation["id"], user["id"]))
        return json_ready(messages)


@router.post("/conversations/{conversation_id}/messages", status_code=201)
def send_message(conversation_id: str, payload: MessageRequest, user: dict = Depends(get_current_user)):
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT c.id FROM conversations c JOIN stores s ON s.id=c.store_id
            WHERE c.public_id::text=%s AND (c.customer_id=%s OR s.owner_id=%s)
            """,
            (conversation_id, user["id"], user["id"]),
        )
        conversation = cursor.fetchone()
        if not conversation:
            raise HTTPException(status_code=404, detail="Không tìm thấy cuộc trò chuyện")
        cursor.execute("INSERT INTO messages(conversation_id,sender_id,content) VALUES (%s,%s,%s) RETURNING id,content,created_at", (conversation["id"], user["id"], payload.content))
        cursor.execute("UPDATE conversations SET updated_at=NOW() WHERE id=%s", (conversation["id"],))
        return json_ready(cursor.fetchone())
