from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from psycopg2.extras import Json

from ..db import transaction
from ..dependencies import require_roles
from ..forecasting import fetch_seller_forecasts
from ..schemas import (
    InventoryRequest,
    OrderStatusRequest,
    ProductRequest,
    ReturnStatusRequest,
    ReviewReplyRequest,
    StoreRequest,
    VoucherRequest,
    WithdrawalRequest,
)
from ..utils import audit, json_ready, slugify


router = APIRouter(prefix="/api/v1/seller", tags=["Seller"])
seller_required = require_roles("seller")


def _get_store(cursor, user_id: int) -> dict:
    cursor.execute("SELECT * FROM stores WHERE owner_id=%s", (user_id,))
    store = cursor.fetchone()
    if not store:
        raise HTTPException(status_code=404, detail="Tài khoản chưa có gian hàng")
    return dict(store)


@router.get("/store")
def get_store(user: dict = Depends(seller_required)):
    with transaction() as cursor:
        return json_ready(_get_store(cursor, user["id"]))


@router.put("/store")
def update_store(payload: StoreRequest, user: dict = Depends(seller_required)):
    with transaction() as cursor:
        store = _get_store(cursor, user["id"])
        cursor.execute(
            """
            UPDATE stores SET name=%s,description=%s,logo_url=%s,banner_url=%s,
                contact_email=%s,contact_phone=%s,updated_at=NOW()
            WHERE id=%s RETURNING *
            """,
            (payload.name, payload.description, payload.logo_url, payload.banner_url,
             payload.contact_email, payload.contact_phone, store["id"]),
        )
        audit(cursor, user["id"], "store.updated", "store", store["public_id"])
        return json_ready(cursor.fetchone())


@router.get("/dashboard")
def dashboard(user: dict = Depends(seller_required)):
    with transaction() as cursor:
        store = _get_store(cursor, user["id"])
        cursor.execute(
            """
            SELECT COUNT(*) FILTER (WHERE status='pending_confirmation') AS pending_orders,
                   COUNT(*) FILTER (WHERE status IN ('confirmed','processing','ready_to_ship')) AS processing_orders,
                   COUNT(*) FILTER (WHERE status='shipping') AS shipping_orders,
                   COALESCE(SUM(total_amount) FILTER (WHERE payment_status='paid'),0) AS paid_revenue,
                   COALESCE(SUM(total_amount) FILTER (WHERE placed_at >= NOW()-INTERVAL '30 days'),0) AS gmv_30d
            FROM orders WHERE store_id=%s
            """,
            (store["id"],),
        )
        order_metrics = cursor.fetchone()
        cursor.execute(
            """
            SELECT COUNT(DISTINCT p.id) AS products,
                   COUNT(*) FILTER (WHERE v.stock_quantity-v.reserved_quantity <= v.low_stock_threshold) AS low_stock_variants,
                   COALESCE(SUM(v.stock_quantity-v.reserved_quantity),0) AS available_units
            FROM products p LEFT JOIN product_variants v ON v.product_id=p.id
            WHERE p.store_id=%s AND p.status<>'archived'
            """,
            (store["id"],),
        )
        inventory_metrics = cursor.fetchone()
        cursor.execute(
            """
            SELECT DATE(placed_at) AS date, COUNT(*) AS orders, COALESCE(SUM(total_amount),0) AS gmv
            FROM orders WHERE store_id=%s AND placed_at >= NOW()-INTERVAL '14 days'
            GROUP BY DATE(placed_at) ORDER BY date
            """,
            (store["id"],),
        )
        trend = cursor.fetchall()
        return json_ready({"store": store, "orders": order_metrics, "inventory": inventory_metrics, "trend": trend})


@router.get("/forecasts")
def demand_forecasts(user: dict = Depends(seller_required)):
    with transaction() as cursor:
        store = _get_store(cursor, user["id"])
        rows = fetch_seller_forecasts(cursor, store["id"])
        return json_ready({
            "items": rows,
            "generated": any(item.get("source") == "ml_model" for item in rows),
            "fallback": "sales_velocity_baseline",
        })


@router.get("/products")
def list_products(status_filter: str | None = Query(default=None, alias="status"), user: dict = Depends(seller_required)):
    with transaction() as cursor:
        store = _get_store(cursor, user["id"])
        params = [store["id"]]
        status_clause = ""
        if status_filter:
            status_clause = " AND p.status=%s"
            params.append(status_filter)
        cursor.execute(
            f"""
            SELECT p.public_id AS id,p.name,p.slug,p.status,p.rejection_reason,p.rating_avg,p.sold_count,p.updated_at,
                   MIN(v.price) AS min_price,SUM(v.stock_quantity-v.reserved_quantity) AS available_stock,
                   (SELECT url FROM product_images WHERE product_id=p.id ORDER BY sort_order,id LIMIT 1) AS image_url
            FROM products p LEFT JOIN product_variants v ON v.product_id=p.id
            WHERE p.store_id=%s {status_clause}
            GROUP BY p.id ORDER BY p.updated_at DESC
            """,
            tuple(params),
        )
        return json_ready(cursor.fetchall())


@router.post("/products", status_code=201)
def create_product(payload: ProductRequest, user: dict = Depends(seller_required)):
    with transaction() as cursor:
        store = _get_store(cursor, user["id"])
        cursor.execute("SELECT 1 FROM categories WHERE id=%s AND is_active", (payload.category_id,))
        if not cursor.fetchone():
            raise HTTPException(status_code=422, detail="Danh mục không hợp lệ")
        if payload.brand_id:
            cursor.execute("SELECT 1 FROM brands WHERE id=%s AND is_active", (payload.brand_id,))
            if not cursor.fetchone():
                raise HTTPException(status_code=422, detail="Thương hiệu không hợp lệ")
        base_slug = slugify(payload.name)
        slug = f"{base_slug}-{uuid4().hex[:8]}"
        product_status = "pending" if payload.submit_for_review else "draft"
        cursor.execute(
            """
            INSERT INTO products(store_id,category_id,brand_id,name,slug,short_description,description,specifications,status)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id,public_id,status
            """,
            (store["id"], payload.category_id, payload.brand_id, payload.name, slug,
             payload.short_description, payload.description, Json(payload.specifications), product_status),
        )
        product = cursor.fetchone()
        for position, url in enumerate(payload.image_urls):
            cursor.execute("INSERT INTO product_images(product_id,url,alt_text,sort_order) VALUES (%s,%s,%s,%s)", (product["id"], url, payload.name, position))
        for variant in payload.variants:
            try:
                cursor.execute(
                    """
                    INSERT INTO product_variants(product_id,sku,title,attributes,price,compare_at_price,stock_quantity,low_stock_threshold)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                    """,
                    (product["id"], variant.sku, variant.title, Json(variant.attributes), variant.price,
                     variant.compare_at_price, variant.stock_quantity, variant.low_stock_threshold),
                )
            except Exception as exc:
                raise HTTPException(status_code=409, detail=f"SKU đã tồn tại: {variant.sku}") from exc
        audit(cursor, user["id"], "product.created", "product", product["public_id"], {"status": product_status})
        return json_ready({"id": product["public_id"], "status": product_status})


@router.put("/products/{product_id}")
def update_product(product_id: str, payload: ProductRequest, user: dict = Depends(seller_required)):
    with transaction() as cursor:
        store = _get_store(cursor, user["id"])
        cursor.execute("SELECT id FROM products WHERE public_id::text=%s AND store_id=%s", (product_id, store["id"]))
        product = cursor.fetchone()
        if not product:
            raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm")
        product_status = "pending" if payload.submit_for_review else "draft"
        cursor.execute(
            """
            UPDATE products SET category_id=%s,brand_id=%s,name=%s,short_description=%s,description=%s,
                specifications=%s,status=%s,rejection_reason=NULL,updated_at=NOW() WHERE id=%s
            """,
            (payload.category_id, payload.brand_id, payload.name, payload.short_description,
             payload.description, Json(payload.specifications), product_status, product["id"]),
        )
        audit(cursor, user["id"], "product.updated", "product", product_id, {"status": product_status})
        return {"id": product_id, "status": product_status}


@router.patch("/variants/{variant_id}/inventory")
def update_inventory(variant_id: int, payload: InventoryRequest, user: dict = Depends(seller_required)):
    with transaction() as cursor:
        store = _get_store(cursor, user["id"])
        cursor.execute(
            """
            UPDATE product_variants v SET stock_quantity=%s,low_stock_threshold=%s,updated_at=NOW()
            FROM products p WHERE v.product_id=p.id AND v.id=%s AND p.store_id=%s
            RETURNING v.id,v.sku,v.stock_quantity,v.low_stock_threshold
            """,
            (payload.stock_quantity, payload.low_stock_threshold, variant_id, store["id"]),
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy biến thể")
        audit(cursor, user["id"], "inventory.updated", "variant", variant_id, payload.model_dump())
        return json_ready(row)


@router.get("/orders")
def list_orders(status_filter: str | None = Query(default=None, alias="status"), user: dict = Depends(seller_required)):
    with transaction() as cursor:
        store = _get_store(cursor, user["id"])
        params = [store["id"]]
        status_clause = ""
        if status_filter:
            status_clause = " AND o.status=%s"
            params.append(status_filter)
        cursor.execute(
            f"""
            SELECT o.public_id AS id,o.order_number,o.status,o.payment_status,o.payment_method,o.total_amount,
                   o.shipping_address,o.placed_at,u.full_name AS customer_name,COUNT(oi.id) AS item_count
            FROM orders o LEFT JOIN users u ON u.id=o.user_id LEFT JOIN order_items oi ON oi.order_id=o.id
            WHERE o.store_id=%s {status_clause} GROUP BY o.id,u.id ORDER BY o.placed_at DESC LIMIT 200
            """,
            tuple(params),
        )
        return json_ready(cursor.fetchall())


@router.patch("/orders/{order_id}/status")
def update_order_status(order_id: str, payload: OrderStatusRequest, user: dict = Depends(seller_required)):
    transitions = {
        "pending_confirmation": {"confirmed", "cancelled"},
        "confirmed": {"processing", "cancelled"},
        "processing": {"ready_to_ship", "cancelled"},
        "ready_to_ship": {"shipping"},
        "shipping": {"delivered"},
    }
    with transaction() as cursor:
        store = _get_store(cursor, user["id"])
        cursor.execute("SELECT * FROM orders WHERE public_id::text=%s AND store_id=%s FOR UPDATE", (order_id, store["id"]))
        order = cursor.fetchone()
        if not order:
            raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng")
        if payload.status not in transitions.get(order["status"], set()):
            raise HTTPException(status_code=409, detail=f"Không thể chuyển từ {order['status']} sang {payload.status}")
        if payload.status == "cancelled":
            cursor.execute("SELECT variant_id,quantity FROM order_items WHERE order_id=%s", (order["id"],))
            for item in cursor.fetchall():
                cursor.execute("UPDATE product_variants SET stock_quantity=stock_quantity+%s WHERE id=%s", (item["quantity"], item["variant_id"]))
        payment_sql = ",payment_status='paid'" if payload.status == "delivered" and order["payment_method"] == "cod" else ""
        cursor.execute(
            f"UPDATE orders SET status=%s,tracking_number=COALESCE(%s,tracking_number),carrier=COALESCE(%s,carrier),updated_at=NOW(){payment_sql} WHERE id=%s",
            (payload.status, payload.tracking_number, payload.carrier, order["id"]),
        )
        cursor.execute("INSERT INTO order_status_history(order_id,from_status,to_status,changed_by,note) VALUES (%s,%s,%s,%s,%s)", (order["id"], order["status"], payload.status, user["id"], payload.note))
        if order["user_id"]:
            cursor.execute(
                "INSERT INTO notifications(user_id,type,title,body,data) VALUES (%s,'order_status','Đơn hàng đã cập nhật',%s,%s)",
                (order["user_id"], f"Đơn {order['order_number']} chuyển sang trạng thái {payload.status}.", Json({"order_id": order_id, "status": payload.status})),
            )
            if payload.status == "delivered":
                cursor.execute(
                    "UPDATE users SET loyalty_points=loyalty_points+FLOOR(%s/10000)::int WHERE id=%s",
                    (order["total_amount"], order["user_id"]),
                )
        audit(cursor, user["id"], "order.status_changed", "order", order_id, {"from": order["status"], "to": payload.status})
        return {"id": order_id, "status": payload.status}


@router.get("/finance")
def finance(user: dict = Depends(seller_required)):
    with transaction() as cursor:
        store = _get_store(cursor, user["id"])
        cursor.execute(
            """
            SELECT COALESCE(SUM(total_amount) FILTER (WHERE payment_status='paid'),0) AS gross_revenue,
                   COALESCE(SUM(total_amount * %s / 100) FILTER (WHERE payment_status='paid'),0) AS platform_fee,
                   COALESCE(SUM(total_amount * (1-%s/100)) FILTER (WHERE payment_status='paid'),0) AS net_revenue,
                   COUNT(*) FILTER (WHERE payment_status='paid') AS paid_orders
            FROM orders WHERE store_id=%s
            """,
            (store["commission_rate"], store["commission_rate"], store["id"]),
        )
        return json_ready({"commission_rate": store["commission_rate"], **dict(cursor.fetchone())})


@router.post("/vouchers", status_code=201)
def create_voucher(payload: VoucherRequest, user: dict = Depends(seller_required)):
    payload = payload.model_dump()
    required = {"code", "discount_type", "discount_value", "ends_at"}
    if not required.issubset(payload):
        raise HTTPException(status_code=422, detail="Thiếu thông tin voucher")
    if payload["discount_type"] not in {"percent", "fixed"}:
        raise HTTPException(status_code=422, detail="discount_type không hợp lệ")
    with transaction() as cursor:
        store = _get_store(cursor, user["id"])
        cursor.execute(
            """
            INSERT INTO vouchers(store_id,code,discount_type,discount_value,min_order_value,max_discount,usage_limit,starts_at,ends_at,is_active)
            VALUES (%s,UPPER(%s),%s,%s,%s,%s,%s,COALESCE(%s::timestamptz,NOW()),%s,%s) RETURNING *
            """,
            (store["id"], payload["code"], payload["discount_type"], payload["discount_value"],
             payload.get("min_order_value", 0), payload.get("max_discount"), payload.get("usage_limit"),
             payload.get("starts_at"), payload["ends_at"], payload.get("is_active", True)),
        )
        return json_ready(cursor.fetchone())


@router.get("/vouchers")
def list_vouchers(user: dict = Depends(seller_required)):
    with transaction() as cursor:
        store = _get_store(cursor, user["id"])
        cursor.execute("SELECT * FROM vouchers WHERE store_id=%s ORDER BY created_at DESC", (store["id"],))
        return json_ready(cursor.fetchall())


@router.patch("/vouchers/{voucher_id}/active")
def set_voucher_active(voucher_id: int, payload: dict, user: dict = Depends(seller_required)):
    with transaction() as cursor:
        store = _get_store(cursor, user["id"])
        cursor.execute(
            "UPDATE vouchers SET is_active=%s WHERE id=%s AND store_id=%s RETURNING *",
            (bool(payload.get("is_active")), voucher_id, store["id"]),
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Voucher not found")
        return json_ready(row)


@router.get("/returns")
def list_returns(status_filter: str | None = Query(default=None, alias="status"), user: dict = Depends(seller_required)):
    with transaction() as cursor:
        store = _get_store(cursor, user["id"])
        params = [store["id"]]
        status_clause = ""
        if status_filter:
            status_clause = " AND rr.status=%s"
            params.append(status_filter)
        cursor.execute(
            f"""
            SELECT rr.public_id AS id,rr.reason,rr.description,rr.evidence_urls,rr.status,
                   rr.resolution_note,rr.created_at,o.order_number,o.total_amount,
                   u.email AS customer_email,u.full_name AS customer_name
            FROM return_requests rr
            JOIN orders o ON o.id=rr.order_id
            JOIN users u ON u.id=rr.user_id
            WHERE o.store_id=%s {status_clause}
            ORDER BY rr.created_at DESC
            """,
            tuple(params),
        )
        return json_ready(cursor.fetchall())


@router.patch("/returns/{return_id}/status")
def update_return_status(return_id: str, payload: ReturnStatusRequest, user: dict = Depends(seller_required)):
    transitions = {
        "requested": {"approved", "rejected"},
        "approved": {"item_received", "closed"},
        "item_received": {"refunded", "closed"},
        "rejected": {"closed"},
    }
    with transaction() as cursor:
        store = _get_store(cursor, user["id"])
        cursor.execute(
            """
            SELECT rr.*,o.id AS order_id,o.user_id AS customer_id
            FROM return_requests rr JOIN orders o ON o.id=rr.order_id
            WHERE rr.public_id::text=%s AND o.store_id=%s
            FOR UPDATE
            """,
            (return_id, store["id"]),
        )
        request = cursor.fetchone()
        if not request:
            raise HTTPException(status_code=404, detail="Return request not found")
        if payload.status not in transitions.get(request["status"], set()):
            raise HTTPException(status_code=409, detail=f"Cannot move return from {request['status']} to {payload.status}")
        cursor.execute(
            "UPDATE return_requests SET status=%s,resolution_note=%s,updated_at=NOW() WHERE id=%s RETURNING public_id AS id,status,resolution_note",
            (payload.status, payload.resolution_note, request["id"]),
        )
        row = cursor.fetchone()
        if payload.status == "refunded":
            cursor.execute("UPDATE orders SET status='returned',payment_status='refunded',updated_at=NOW() WHERE id=%s", (request["order_id"],))
        if request["customer_id"]:
            cursor.execute(
                "INSERT INTO notifications(user_id,type,title,body,data) VALUES (%s,'return_status','Yeu cau doi tra da cap nhat',%s,%s)",
                (request["customer_id"], f"Yeu cau doi tra chuyen sang {payload.status}.", Json({"return_id": return_id, "status": payload.status})),
            )
        audit(cursor, user["id"], "return.status_changed", "return", return_id, {"status": payload.status})
        return json_ready(row)


@router.get("/reviews")
def list_reviews(user: dict = Depends(seller_required)):
    with transaction() as cursor:
        store = _get_store(cursor, user["id"])
        cursor.execute(
            """
            SELECT r.id,r.rating,r.title,r.content,r.media_urls,r.seller_reply,r.status,r.created_at,
                   p.public_id AS product_id,p.name AS product_name,u.full_name AS customer_name
            FROM reviews r
            JOIN products p ON p.id=r.product_id
            JOIN users u ON u.id=r.user_id
            WHERE p.store_id=%s
            ORDER BY r.created_at DESC LIMIT 300
            """,
            (store["id"],),
        )
        return json_ready(cursor.fetchall())


@router.patch("/reviews/{review_id}/reply")
def reply_review(review_id: int, payload: ReviewReplyRequest, user: dict = Depends(seller_required)):
    with transaction() as cursor:
        store = _get_store(cursor, user["id"])
        cursor.execute(
            """
            UPDATE reviews r SET seller_reply=%s,updated_at=NOW()
            FROM products p
            WHERE r.product_id=p.id AND p.store_id=%s AND r.id=%s
            RETURNING r.id,r.seller_reply
            """,
            (payload.reply, store["id"], review_id),
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Review not found")
        audit(cursor, user["id"], "review.replied", "review", review_id)
        return json_ready(row)


@router.get("/finance/withdrawals")
def list_withdrawals(user: dict = Depends(seller_required)):
    with transaction() as cursor:
        store = _get_store(cursor, user["id"])
        cursor.execute("SELECT * FROM seller_payout_requests WHERE store_id=%s ORDER BY requested_at DESC", (store["id"],))
        return json_ready(cursor.fetchall())


@router.post("/finance/withdrawals", status_code=201)
def request_withdrawal(payload: WithdrawalRequest, user: dict = Depends(seller_required)):
    with transaction() as cursor:
        store = _get_store(cursor, user["id"])
        amount = Decimal(str(payload.amount))
        cursor.execute(
            """
            SELECT COALESCE(SUM(total_amount * (1-%s/100)) FILTER (WHERE payment_status='paid'),0) AS net_revenue
            FROM orders WHERE store_id=%s
            """,
            (store["commission_rate"], store["id"]),
        )
        net_revenue = cursor.fetchone()["net_revenue"]
        cursor.execute(
            """
            SELECT COALESCE(SUM(amount) FILTER (WHERE status IN ('requested','approved','paid')),0) AS requested
            FROM seller_payout_requests WHERE store_id=%s
            """,
            (store["id"],),
        )
        requested = cursor.fetchone()["requested"]
        available = net_revenue - requested
        if amount > available:
            raise HTTPException(status_code=409, detail="Withdrawal amount exceeds available balance")
        cursor.execute(
            """
            INSERT INTO seller_payout_requests(store_id,amount,bank_account,bank_name,account_holder)
            VALUES (%s,%s,%s,%s,%s)
            RETURNING public_id AS id,amount,status,requested_at
            """,
            (store["id"], amount, payload.bank_account, payload.bank_name, payload.account_holder),
        )
        row = cursor.fetchone()
        audit(cursor, user["id"], "payout.requested", "payout", row["id"], {"amount": str(amount)})
        return json_ready(row)
