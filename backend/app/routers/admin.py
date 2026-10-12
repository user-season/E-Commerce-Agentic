from fastapi import APIRouter, Depends, HTTPException, Query

from ..db import transaction
from ..dependencies import require_roles
from psycopg2.extras import Json

from ..schemas import (
    BrandRequest,
    CategoryRequest,
    ContentBlockRequest,
    ModerationRequest,
    ReturnStatusRequest,
    SystemSettingRequest,
    UserStatusRequest,
    VoucherRequest,
)
from ..utils import audit, json_ready, slugify


router = APIRouter(prefix="/api/v1/admin", tags=["Admin"])
admin_required = require_roles("admin")


@router.get("/dashboard")
def dashboard(user: dict = Depends(admin_required)):
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM users WHERE status='active') AS active_users,
                (SELECT COUNT(*) FROM stores WHERE status='pending') AS pending_stores,
                (SELECT COUNT(*) FROM products WHERE status='pending') AS pending_products,
                (SELECT COUNT(*) FROM orders WHERE placed_at>=NOW()-INTERVAL '24 hours') AS orders_24h,
                (SELECT COALESCE(SUM(total_amount),0) FROM orders WHERE placed_at>=NOW()-INTERVAL '30 days') AS gmv_30d,
                (SELECT COALESCE(SUM(o.total_amount*s.commission_rate/100),0) FROM orders o JOIN stores s ON s.id=o.store_id WHERE o.payment_status='paid') AS platform_revenue,
                (SELECT COUNT(*) FROM return_requests WHERE status='requested') AS pending_returns
            """
        )
        metrics = cursor.fetchone()
        cursor.execute(
            """
            SELECT DATE(placed_at) AS date,COUNT(*) AS orders,COALESCE(SUM(total_amount),0) AS gmv
            FROM orders WHERE placed_at>=NOW()-INTERVAL '14 days' GROUP BY DATE(placed_at) ORDER BY date
            """
        )
        return json_ready({"metrics": metrics, "trend": cursor.fetchall()})


@router.get("/users")
def users(role: str | None = None, status_filter: str | None = Query(default=None, alias="status"), user: dict = Depends(admin_required)):
    where = ["1=1"]
    params = []
    if role:
        where.append("role=%s")
        params.append(role)
    if status_filter:
        where.append("status=%s")
        params.append(status_filter)
    with transaction() as cursor:
        cursor.execute(
            f"SELECT public_id AS id,email,phone,full_name,role,status,email_verified,last_login_at,created_at FROM users WHERE {' AND '.join(where)} ORDER BY created_at DESC LIMIT 300",
            tuple(params),
        )
        return json_ready(cursor.fetchall())


@router.patch("/users/{user_id}/status")
def update_user_status(user_id: str, payload: UserStatusRequest, user: dict = Depends(admin_required)):
    with transaction() as cursor:
        cursor.execute("UPDATE users SET status=%s,updated_at=NOW() WHERE public_id::text=%s AND role<>'admin' RETURNING id,public_id,status", (payload.status, user_id))
        target = cursor.fetchone()
        if not target:
            raise HTTPException(status_code=404, detail="Không tìm thấy người dùng")
        audit(cursor, user["id"], "user.status_changed", "user", user_id, {"status": payload.status, "reason": payload.reason})
        return json_ready(target)


@router.get("/stores")
def stores(status_filter: str | None = Query(default=None, alias="status"), user: dict = Depends(admin_required)):
    with transaction() as cursor:
        if status_filter:
            cursor.execute("SELECT s.*,u.email AS owner_email,u.full_name AS owner_name FROM stores s JOIN users u ON u.id=s.owner_id WHERE s.status=%s ORDER BY s.created_at", (status_filter,))
        else:
            cursor.execute("SELECT s.*,u.email AS owner_email,u.full_name AS owner_name FROM stores s JOIN users u ON u.id=s.owner_id ORDER BY s.created_at DESC")
        return json_ready(cursor.fetchall())


@router.patch("/stores/{store_id}/approval")
def approve_store(store_id: str, payload: ModerationRequest, user: dict = Depends(admin_required)):
    if payload.status not in {"active", "rejected"}:
        raise HTTPException(status_code=422, detail="Trạng thái xét duyệt không hợp lệ")
    store_status = "approved" if payload.status == "active" else "rejected"
    with transaction() as cursor:
        cursor.execute("UPDATE stores SET status=%s,updated_at=NOW() WHERE public_id::text=%s RETURNING id,owner_id,public_id,status", (store_status, store_id))
        store = cursor.fetchone()
        if not store:
            raise HTTPException(status_code=404, detail="Không tìm thấy gian hàng")
        cursor.execute(
            "INSERT INTO notifications(user_id,type,title,body,data) VALUES (%s,'store_moderation','Kết quả xét duyệt gian hàng',%s,%s)",
            (store["owner_id"], f"Gian hàng của bạn đã được cập nhật: {store_status}.", "{}"),
        )
        audit(cursor, user["id"], "store.moderated", "store", store_id, {"status": store_status, "reason": payload.reason})
        return json_ready(store)


@router.get("/products")
def products(status_filter: str | None = Query(default="pending", alias="status"), user: dict = Depends(admin_required)):
    if status_filter == "all":
        status_filter = None
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT p.public_id AS id,p.name,p.status,p.short_description,p.created_at,s.name AS store_name,
                   c.name AS category_name,(SELECT url FROM product_images WHERE product_id=p.id ORDER BY sort_order,id LIMIT 1) AS image_url
            FROM products p JOIN stores s ON s.id=p.store_id JOIN categories c ON c.id=p.category_id
            WHERE (%s IS NULL OR p.status=%s) ORDER BY p.created_at LIMIT 300
            """,
            (status_filter, status_filter),
        )
        return json_ready(cursor.fetchall())


@router.patch("/products/{product_id}/moderation")
def moderate_product(product_id: str, payload: ModerationRequest, user: dict = Depends(admin_required)):
    with transaction() as cursor:
        cursor.execute(
            """
            UPDATE products SET status=%s,rejection_reason=%s,updated_at=NOW()
            WHERE public_id::text=%s RETURNING id,public_id,store_id,status
            """,
            (payload.status, payload.reason if payload.status == "rejected" else None, product_id),
        )
        product = cursor.fetchone()
        if not product:
            raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm")
        cursor.execute("SELECT owner_id FROM stores WHERE id=%s", (product["store_id"],))
        owner_id = cursor.fetchone()["owner_id"]
        cursor.execute(
            "INSERT INTO notifications(user_id,type,title,body,data) VALUES (%s,'product_moderation','Kết quả kiểm duyệt sản phẩm',%s,%s)",
            (owner_id, f"Sản phẩm đã được cập nhật: {payload.status}.", "{}"),
        )
        audit(cursor, user["id"], "product.moderated", "product", product_id, {"status": payload.status, "reason": payload.reason})
        return json_ready(product)


@router.get("/returns")
def returns(status_filter: str | None = Query(default="requested", alias="status"), user: dict = Depends(admin_required)):
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT rr.public_id AS id,rr.reason,rr.description,rr.status,rr.created_at,o.order_number,
                   u.email AS customer_email,s.name AS store_name
            FROM return_requests rr JOIN orders o ON o.id=rr.order_id JOIN users u ON u.id=rr.user_id
            JOIN stores s ON s.id=o.store_id WHERE (%s IS NULL OR rr.status=%s) ORDER BY rr.created_at
            """,
            (status_filter, status_filter),
        )
        return json_ready(cursor.fetchall())


@router.patch("/returns/{return_id}/status")
def update_return(return_id: str, payload: ReturnStatusRequest, user: dict = Depends(admin_required)):
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT rr.*,o.id AS order_id,o.user_id AS customer_id
            FROM return_requests rr JOIN orders o ON o.id=rr.order_id
            WHERE rr.public_id::text=%s
            FOR UPDATE
            """,
            (return_id,),
        )
        request = cursor.fetchone()
        if not request:
            raise HTTPException(status_code=404, detail="Return request not found")
        cursor.execute(
            "UPDATE return_requests SET status=%s,resolution_note=%s,updated_at=NOW() WHERE id=%s RETURNING public_id AS id,status,resolution_note",
            (payload.status, payload.resolution_note, request["id"]),
        )
        row = cursor.fetchone()
        if payload.status == "refunded":
            cursor.execute("UPDATE orders SET status='returned',payment_status='refunded',updated_at=NOW() WHERE id=%s", (request["order_id"],))
        audit(cursor, user["id"], "return.admin_status_changed", "return", return_id, {"status": payload.status})
        return json_ready(row)


@router.get("/categories")
def categories(user: dict = Depends(admin_required)):
    with transaction() as cursor:
        cursor.execute("SELECT * FROM categories ORDER BY sort_order,name")
        return json_ready(cursor.fetchall())


@router.post("/categories", status_code=201)
def create_category(payload: CategoryRequest, user: dict = Depends(admin_required)):
    category_slug = payload.slug or slugify(payload.name)
    with transaction() as cursor:
        cursor.execute(
            """
            INSERT INTO categories(parent_id,name,slug,image_url,is_active,sort_order)
            VALUES (%s,%s,%s,%s,%s,%s) RETURNING *
            """,
            (payload.parent_id, payload.name, category_slug, payload.image_url, payload.is_active, payload.sort_order),
        )
        row = cursor.fetchone()
        audit(cursor, user["id"], "category.created", "category", row["id"])
        return json_ready(row)


@router.put("/categories/{category_id}")
def update_category(category_id: int, payload: CategoryRequest, user: dict = Depends(admin_required)):
    category_slug = payload.slug or slugify(payload.name)
    with transaction() as cursor:
        cursor.execute(
            """
            UPDATE categories SET parent_id=%s,name=%s,slug=%s,image_url=%s,is_active=%s,sort_order=%s
            WHERE id=%s RETURNING *
            """,
            (payload.parent_id, payload.name, category_slug, payload.image_url, payload.is_active, payload.sort_order, category_id),
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Category not found")
        audit(cursor, user["id"], "category.updated", "category", category_id)
        return json_ready(row)


@router.get("/brands")
def brands(user: dict = Depends(admin_required)):
    with transaction() as cursor:
        cursor.execute("SELECT * FROM brands ORDER BY name")
        return json_ready(cursor.fetchall())


@router.post("/brands", status_code=201)
def create_brand(payload: BrandRequest, user: dict = Depends(admin_required)):
    brand_slug = payload.slug or slugify(payload.name)
    with transaction() as cursor:
        cursor.execute(
            "INSERT INTO brands(name,slug,logo_url,is_active) VALUES (%s,%s,%s,%s) RETURNING *",
            (payload.name, brand_slug, payload.logo_url, payload.is_active),
        )
        row = cursor.fetchone()
        audit(cursor, user["id"], "brand.created", "brand", row["id"])
        return json_ready(row)


@router.put("/brands/{brand_id}")
def update_brand(brand_id: int, payload: BrandRequest, user: dict = Depends(admin_required)):
    brand_slug = payload.slug or slugify(payload.name)
    with transaction() as cursor:
        cursor.execute(
            "UPDATE brands SET name=%s,slug=%s,logo_url=%s,is_active=%s WHERE id=%s RETURNING *",
            (payload.name, brand_slug, payload.logo_url, payload.is_active, brand_id),
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Brand not found")
        audit(cursor, user["id"], "brand.updated", "brand", brand_id)
        return json_ready(row)


@router.get("/content")
def list_content(placement: str | None = None, user: dict = Depends(admin_required)):
    with transaction() as cursor:
        if placement:
            cursor.execute("SELECT * FROM content_blocks WHERE placement=%s ORDER BY sort_order,id", (placement,))
        else:
            cursor.execute("SELECT * FROM content_blocks ORDER BY placement,sort_order,id")
        return json_ready(cursor.fetchall())


@router.post("/content", status_code=201)
def create_content(payload: ContentBlockRequest, user: dict = Depends(admin_required)):
    with transaction() as cursor:
        cursor.execute(
            """
            INSERT INTO content_blocks(key,title,body,image_url,link_url,placement,is_active,sort_order)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(key) DO UPDATE SET title=EXCLUDED.title,body=EXCLUDED.body,image_url=EXCLUDED.image_url,
                link_url=EXCLUDED.link_url,placement=EXCLUDED.placement,is_active=EXCLUDED.is_active,
                sort_order=EXCLUDED.sort_order,updated_at=NOW()
            RETURNING *
            """,
            (
                payload.key, payload.title, payload.body, payload.image_url, payload.link_url,
                payload.placement, payload.is_active, payload.sort_order,
            ),
        )
        row = cursor.fetchone()
        audit(cursor, user["id"], "content.upserted", "content", payload.key)
        return json_ready(row)


@router.get("/settings")
def list_settings(user: dict = Depends(admin_required)):
    with transaction() as cursor:
        cursor.execute("SELECT key,value,updated_at FROM system_settings ORDER BY key")
        return json_ready(cursor.fetchall())


@router.put("/settings/{setting_key}")
def set_setting(setting_key: str, payload: SystemSettingRequest, user: dict = Depends(admin_required)):
    with transaction() as cursor:
        cursor.execute(
            """
            INSERT INTO system_settings(key,value) VALUES (%s,%s)
            ON CONFLICT(key) DO UPDATE SET value=EXCLUDED.value,updated_at=NOW()
            RETURNING key,value,updated_at
            """,
            (setting_key, Json(payload.value)),
        )
        row = cursor.fetchone()
        audit(cursor, user["id"], "setting.updated", "setting", setting_key)
        return json_ready(row)


@router.post("/vouchers", status_code=201)
def create_platform_voucher(payload: VoucherRequest, user: dict = Depends(admin_required)):
    with transaction() as cursor:
        cursor.execute(
            """
            INSERT INTO vouchers(store_id,code,discount_type,discount_value,min_order_value,max_discount,usage_limit,starts_at,ends_at,is_active)
            VALUES (NULL,UPPER(%s),%s,%s,%s,%s,%s,COALESCE(%s::timestamptz,NOW()),%s,%s)
            RETURNING *
            """,
            (
                payload.code, payload.discount_type, payload.discount_value,
                payload.min_order_value, payload.max_discount, payload.usage_limit,
                payload.starts_at, payload.ends_at, payload.is_active,
            ),
        )
        row = cursor.fetchone()
        audit(cursor, user["id"], "voucher.platform_created", "voucher", row["id"])
        return json_ready(row)


@router.get("/payouts")
def payouts(status_filter: str | None = Query(default=None, alias="status"), user: dict = Depends(admin_required)):
    with transaction() as cursor:
        if status_filter:
            cursor.execute(
                """
                SELECT pr.*,s.name AS store_name,u.email AS seller_email
                FROM seller_payout_requests pr
                JOIN stores s ON s.id=pr.store_id JOIN users u ON u.id=s.owner_id
                WHERE pr.status=%s ORDER BY pr.requested_at DESC
                """,
                (status_filter,),
            )
        else:
            cursor.execute(
                """
                SELECT pr.*,s.name AS store_name,u.email AS seller_email
                FROM seller_payout_requests pr
                JOIN stores s ON s.id=pr.store_id JOIN users u ON u.id=s.owner_id
                ORDER BY pr.requested_at DESC
                """
            )
        return json_ready(cursor.fetchall())


@router.patch("/payouts/{payout_id}/status")
def update_payout(payout_id: str, payload: dict, user: dict = Depends(admin_required)):
    payout_status = payload.get("status")
    if payout_status not in {"approved", "paid", "rejected", "cancelled"}:
        raise HTTPException(status_code=422, detail="Invalid payout status")
    with transaction() as cursor:
        cursor.execute(
            """
            UPDATE seller_payout_requests SET status=%s,resolution_note=%s,updated_at=NOW()
            WHERE public_id::text=%s
            RETURNING public_id AS id,status,resolution_note
            """,
            (payout_status, payload.get("resolution_note", ""), payout_id),
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Payout not found")
        audit(cursor, user["id"], "payout.status_changed", "payout", payout_id, {"status": payout_status})
        return json_ready(row)
