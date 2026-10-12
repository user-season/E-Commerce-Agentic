import logging

from psycopg2.extras import Json

from .config import settings
from .db import transaction
from .security import hash_password


logger = logging.getLogger(__name__)


DEMO_PRODUCTS = [
    {
        "name": "Tai nghe Nova Air Pro",
        "slug": "tai-nghe-nova-air-pro",
        "category": "dien-tu",
        "brand": "nova",
        "description": "Tai nghe không dây chống ồn chủ động, âm thanh cân bằng và thời lượng pin 30 giờ.",
        "image": "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=1200&q=85",
        "sku": "NOVA-AIR-PRO-BLK",
        "variant": "Đen graphite",
        "price": 2390000,
        "compare": 2890000,
        "stock": 42,
    },
    {
        "name": "Đồng hồ Atlas Active S",
        "slug": "dong-ho-atlas-active-s",
        "category": "dien-tu",
        "brand": "atlas",
        "description": "Đồng hồ thông minh theo dõi sức khỏe, GPS và chống nước 5 ATM.",
        "image": "https://images.unsplash.com/photo-1523275335684-37898b6baf30?auto=format&fit=crop&w=1200&q=85",
        "sku": "ATLAS-ACTIVE-S",
        "variant": "Xám titanium",
        "price": 3190000,
        "compare": 3590000,
        "stock": 28,
    },
    {
        "name": "Túi da Mori Studio",
        "slug": "tui-da-mori-studio",
        "category": "thoi-trang",
        "brand": "mori",
        "description": "Túi đeo vai tối giản, ngăn chứa linh hoạt và chất liệu da thân thiện môi trường.",
        "image": "https://images.unsplash.com/photo-1584917865442-de89df76afd3?auto=format&fit=crop&w=1200&q=85",
        "sku": "MORI-STUDIO-TAN",
        "variant": "Nâu caramel",
        "price": 1290000,
        "compare": 1590000,
        "stock": 16,
    },
    {
        "name": "Đèn bàn Luma Arc",
        "slug": "den-ban-luma-arc",
        "category": "nha-cua",
        "brand": "luma",
        "description": "Đèn LED điều chỉnh nhiệt màu, cảm ứng chạm và chế độ tập trung bảo vệ mắt.",
        "image": "https://images.unsplash.com/photo-1507473885765-e6ed057f782c?auto=format&fit=crop&w=1200&q=85",
        "sku": "LUMA-ARC-WHT",
        "variant": "Trắng ngà",
        "price": 890000,
        "compare": 1090000,
        "stock": 35,
    },
    {
        "name": "Bộ chăm sóc da Luma Daily",
        "slug": "bo-cham-soc-da-luma-daily",
        "category": "lam-dep",
        "brand": "luma",
        "description": "Bộ ba làm sạch, dưỡng ẩm và chống nắng dịu nhẹ cho chu trình hằng ngày.",
        "image": "https://images.unsplash.com/photo-1556228578-8c89e6adf883?auto=format&fit=crop&w=1200&q=85",
        "sku": "LUMA-DAILY-SET",
        "variant": "Bộ tiêu chuẩn",
        "price": 760000,
        "compare": 920000,
        "stock": 54,
    },
    {
        "name": "Giày chạy Atlas Flow 2",
        "slug": "giay-chay-atlas-flow-2",
        "category": "the-thao",
        "brand": "atlas",
        "description": "Giày chạy hằng ngày với đệm phản hồi tốt, thân giày thoáng khí và đế bám đường.",
        "image": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=1200&q=85",
        "sku": "ATLAS-FLOW2-42",
        "variant": "Đỏ / size 42",
        "price": 1890000,
        "compare": 2190000,
        "stock": 21,
    },
]


def _ensure_user(cursor, email: str, password: str, full_name: str, role: str) -> dict | None:
    if not email or not password:
        return None
    cursor.execute("SELECT * FROM users WHERE LOWER(email) = LOWER(%s)", (email,))
    user = cursor.fetchone()
    if user:
        return dict(user)
    cursor.execute(
        """
        INSERT INTO users(email, password_hash, full_name, role, status, email_verified)
        VALUES (%s, %s, %s, %s, 'active', TRUE)
        RETURNING *
        """,
        (email.lower(), hash_password(password), full_name, role),
    )
    user = dict(cursor.fetchone())
    cursor.execute("INSERT INTO carts(user_id) VALUES (%s) ON CONFLICT DO NOTHING", (user["id"],))
    return user


def bootstrap_demo_data() -> None:
    with transaction() as cursor:
        _ensure_user(
            cursor,
            settings.bootstrap_admin_email,
            settings.bootstrap_admin_password,
            "Quản trị hệ thống",
            "admin",
        )
        seller = _ensure_user(
            cursor,
            settings.bootstrap_seller_email,
            settings.bootstrap_seller_password,
            "Nova Official",
            "seller",
        )
        _ensure_user(
            cursor,
            settings.bootstrap_customer_email,
            settings.bootstrap_customer_password,
            "Khách hàng Demo",
            "customer",
        )

        if not seller:
            return

        cursor.execute("SELECT id FROM stores WHERE owner_id = %s", (seller["id"],))
        store = cursor.fetchone()
        if store:
            store_id = store["id"]
            cursor.execute("UPDATE stores SET status = 'approved' WHERE id = %s", (store_id,))
        else:
            cursor.execute(
                """
                INSERT INTO stores(owner_id, name, slug, description, contact_email, status, rating_avg)
                VALUES (%s, 'Nova Select', 'nova-select',
                        'Gian hàng tuyển chọn sản phẩm công nghệ và phong cách sống.', %s, 'approved', 4.8)
                RETURNING id
                """,
                (seller["id"], seller["email"]),
            )
            store_id = cursor.fetchone()["id"]

        for item in DEMO_PRODUCTS:
            cursor.execute("SELECT id FROM products WHERE slug = %s", (item["slug"],))
            if cursor.fetchone():
                continue
            cursor.execute("SELECT id FROM categories WHERE slug = %s", (item["category"],))
            category_id = cursor.fetchone()["id"]
            cursor.execute("SELECT id FROM brands WHERE slug = %s", (item["brand"],))
            brand_id = cursor.fetchone()["id"]
            cursor.execute(
                """
                INSERT INTO products(
                    store_id, category_id, brand_id, name, slug, short_description,
                    description, specifications, status, rating_avg, rating_count, sold_count
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'active', 4.7, 128, 320)
                RETURNING id
                """,
                (
                    store_id,
                    category_id,
                    brand_id,
                    item["name"],
                    item["slug"],
                    item["description"],
                    item["description"],
                    Json({"Bảo hành": "12 tháng", "Xuất xứ": "Chính hãng"}),
                ),
            )
            product_id = cursor.fetchone()["id"]
            cursor.execute(
                "INSERT INTO product_images(product_id, url, alt_text) VALUES (%s, %s, %s)",
                (product_id, item["image"], item["name"]),
            )
            cursor.execute(
                """
                INSERT INTO product_variants(
                    product_id, sku, title, attributes, price, compare_at_price, stock_quantity
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    product_id,
                    item["sku"],
                    item["variant"],
                    Json({"Phiên bản": item["variant"]}),
                    item["price"],
                    item["compare"],
                    item["stock"],
                ),
            )

    logger.info("Commerce demo data is ready")



