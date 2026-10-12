from fastapi import APIRouter, HTTPException, Query

from ..db import transaction
from ..utils import json_ready


router = APIRouter(prefix="/api/v1/catalog", tags=["Catalog"])


@router.get("/facets")
def facets():
    with transaction() as cursor:
        cursor.execute("SELECT id, name, slug, image_url FROM categories WHERE is_active ORDER BY sort_order, name")
        categories = cursor.fetchall()
        cursor.execute("SELECT id, name, slug, logo_url FROM brands WHERE is_active ORDER BY name")
        brands = cursor.fetchall()
    return json_ready({"categories": categories, "brands": brands})


@router.get("/content")
def content_blocks(placement: str | None = None):
    with transaction() as cursor:
        if placement:
            cursor.execute(
                """
                SELECT key,title,body,image_url,link_url,placement
                FROM content_blocks
                WHERE is_active AND placement=%s
                ORDER BY sort_order,id
                """,
                (placement,),
            )
        else:
            cursor.execute(
                """
                SELECT key,title,body,image_url,link_url,placement
                FROM content_blocks
                WHERE is_active
                ORDER BY placement,sort_order,id
                """
            )
        return json_ready(cursor.fetchall())


@router.get("/products")
def list_products(
    q: str | None = Query(default=None, max_length=120),
    category: str | None = None,
    brand: str | None = None,
    min_price: float | None = Query(default=None, ge=0),
    max_price: float | None = Query(default=None, ge=0),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    sort: str = Query(default="newest", pattern="^(newest|price_asc|price_desc|rating|popular)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=24, ge=1, le=60),
):
    where = ["p.status = 'active'", "s.status = 'approved'", "v.is_active = TRUE"]
    params: list = []
    if q:
        where.append("to_tsvector('simple', p.name || ' ' || p.short_description) @@ plainto_tsquery('simple', %s)")
        params.append(q)
    if category:
        where.append("c.slug = %s")
        params.append(category)
    if brand:
        where.append("b.slug = %s")
        params.append(brand)
    if min_rating is not None:
        where.append("p.rating_avg >= %s")
        params.append(min_rating)

    having = []
    if min_price is not None:
        having.append("MIN(v.price) >= %s")
        params.append(min_price)
    if max_price is not None:
        having.append("MIN(v.price) <= %s")
        params.append(max_price)

    order_by = {
        "newest": "p.created_at DESC",
        "price_asc": "min_price ASC",
        "price_desc": "min_price DESC",
        "rating": "p.rating_avg DESC, p.rating_count DESC",
        "popular": "p.sold_count DESC, p.rating_avg DESC",
    }[sort]
    where_sql = " AND ".join(where)
    having_sql = f"HAVING {' AND '.join(having)}" if having else ""

    with transaction() as cursor:
        cursor.execute(
            f"""
            SELECT COUNT(*) AS total FROM (
                SELECT p.id
                FROM products p
                JOIN stores s ON s.id = p.store_id
                JOIN categories c ON c.id = p.category_id
                LEFT JOIN brands b ON b.id = p.brand_id
                JOIN product_variants v ON v.product_id = p.id
                WHERE {where_sql}
                GROUP BY p.id
                {having_sql}
            ) filtered
            """,
            tuple(params),
        )
        total = cursor.fetchone()["total"]
        cursor.execute(
            f"""
            SELECT
                p.public_id AS id, p.name, p.slug, p.short_description,
                p.rating_avg, p.rating_count, p.sold_count,
                s.name AS store_name, s.slug AS store_slug,
                c.name AS category_name, c.slug AS category_slug,
                b.name AS brand_name, b.slug AS brand_slug,
                MIN(v.price) AS min_price,
                MAX(v.compare_at_price) AS compare_at_price,
                SUM(GREATEST(v.stock_quantity - v.reserved_quantity, 0)) AS available_stock,
                (SELECT pi.url FROM product_images pi WHERE pi.product_id = p.id ORDER BY pi.sort_order, pi.id LIMIT 1) AS image_url
            FROM products p
            JOIN stores s ON s.id = p.store_id
            JOIN categories c ON c.id = p.category_id
            LEFT JOIN brands b ON b.id = p.brand_id
            JOIN product_variants v ON v.product_id = p.id
            WHERE {where_sql}
            GROUP BY p.id, s.id, c.id, b.id
            {having_sql}
            ORDER BY {order_by}
            LIMIT %s OFFSET %s
            """,
            tuple(params + [page_size, (page - 1) * page_size]),
        )
        items = cursor.fetchall()

    return json_ready({
        "items": items,
        "pagination": {"page": page, "page_size": page_size, "total": total, "pages": (total + page_size - 1) // page_size},
    })


@router.get("/products/{product_id}")
def product_detail(product_id: str):
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT p.id AS internal_id, p.public_id AS id, p.name, p.slug,
                   p.short_description, p.description, p.specifications, p.rating_avg,
                   p.rating_count, p.sold_count, p.created_at,
                   s.name AS store_name, s.slug AS store_slug,
                   s.rating_avg AS store_rating, c.name AS category_name, c.slug AS category_slug,
                   b.name AS brand_name
            FROM products p
            JOIN stores s ON s.id = p.store_id
            JOIN categories c ON c.id = p.category_id
            LEFT JOIN brands b ON b.id = p.brand_id
            WHERE p.public_id::text = %s AND p.status = 'active' AND s.status = 'approved'
            """,
            (product_id,),
        )
        product = cursor.fetchone()
        if not product:
            raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm")

        cursor.execute(
            """
            SELECT id, public_id, sku, title, attributes, price, compare_at_price,
                   GREATEST(stock_quantity - reserved_quantity, 0) AS available_stock
            FROM product_variants WHERE product_id = %s AND is_active ORDER BY id
            """,
            (product["internal_id"],),
        )
        variants = cursor.fetchall()
        cursor.execute("SELECT url, alt_text FROM product_images WHERE product_id = %s ORDER BY sort_order, id", (product["internal_id"],))
        images = cursor.fetchall()
        cursor.execute(
            """
            SELECT r.id, r.rating, r.title, r.content, r.media_urls, r.seller_reply, r.created_at,
                   u.full_name AS reviewer_name
            FROM reviews r JOIN users u ON u.id = r.user_id
            WHERE r.product_id = %s AND r.status = 'published'
            ORDER BY r.created_at DESC LIMIT 20
            """,
            (product["internal_id"],),
        )
        reviews = cursor.fetchall()

    product = dict(product)
    product.pop("internal_id", None)
    return json_ready({"product": product, "variants": variants, "images": images, "reviews": reviews})
