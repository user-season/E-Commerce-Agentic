-- =============================================================================
-- Synthetic recommendation/recommender dataset for local demo and integration tests.
--
-- Run after 01-init.sql, 02-init_mock.sql, 03-init_mock.sql, and (if used)
-- 04-init_mock_ml.sql. The script intentionally requires the 10 demo shops,
-- 10 demo root categories, demo brands, and CUSTOMER role created by 03-init_mock.sql.
-- It adds namespaced synthetic customers, 8 child categories, 108 products
-- (96 eligible + 12 deliberately ineligible), variants/inventory, and 400
-- marketplace checkouts. Of the checkouts, 320 are fully delivered, 20 are
-- mixed delivered/cancelled across shops, and 60 have no delivered shop order.
-- Customers 1..60 have regular history, 61..70 have two delivered checkouts,
-- and 71..80 have no delivered checkouts (cold-start coverage).
-- Thus 340 checkouts have at least one delivered shop order; only those
-- delivered shop-order lines should be exported to recommender.
--
-- No wishlist/click/cart events are required by the current recommender algorithms.
-- All user accounts are synthetic; no real customer data is included.
-- Re-running is idempotent for the rows owned by this seed namespace.
-- =============================================================================

BEGIN;

-- Stable synthetic customers. Existing demo users and role data are not changed.
INSERT INTO users (
    id, email, phone, password_hash, full_name, status,
    email_verified_at, created_at, updated_at
)
SELECT
    ('00000005-0000-0000-0001-' || lpad(n::text, 12, '0'))::uuid,
    'recommender.demo.customer.' || lpad(n::text, 3, '0') || '@synthetic.invalid',
    '098500' || lpad(n::text, 6, '0'),
    '$argon2id$v=19$m=65536,t=3,p=4$wij5/HQQzPArA1RgaQogcg$dazDD7SwhqHyNXiV7xPJrQF7kAs6Wxl9vVMsst/NhdI',
    'Khách thử nghiệm recommender ' || lpad(n::text, 3, '0'),
    'active',
    NOW() - INTERVAL '100 days',
    NOW() - INTERVAL '100 days',
    NOW() - INTERVAL '100 days'
FROM generate_series(1, 80) AS g(n)
ON CONFLICT (id) DO NOTHING;

INSERT INTO user_roles (user_id, role_id)
SELECT u.id, r.id
FROM generate_series(1, 80) AS g(n)
JOIN users u
  ON u.id = ('00000005-0000-0000-0001-' || lpad(g.n::text, 12, '0'))::uuid
JOIN roles r ON r.code = 'CUSTOMER'
ON CONFLICT (user_id, role_id) DO NOTHING;

-- Eight specific child categories under the existing demo root categories.
-- Group pairs below are intentionally complementary: 1/2, 3/4, 5/6, 7/8.
INSERT INTO categories (id, parent_id, name, slug, is_active)
VALUES
 ('00000005-0000-0000-0005-000000000001','00000003-0000-0000-0005-000000000001','Điện thoại thông minh','recommender-dien-thoai-thong-minh',TRUE),
 ('00000005-0000-0000-0005-000000000002','00000003-0000-0000-0005-000000000001','Ốp lưng và phụ kiện điện thoại','recommender-op-lung-phu-kien-dien-thoai',TRUE),
 ('00000005-0000-0000-0005-000000000003','00000003-0000-0000-0005-000000000002','Laptop văn phòng','recommender-laptop-van-phong',TRUE),
 ('00000005-0000-0000-0005-000000000004','00000003-0000-0000-0005-000000000002','Chuột máy tính','recommender-chuot-may-tinh',TRUE),
 ('00000005-0000-0000-0005-000000000005','00000003-0000-0000-0005-000000000003','Tai nghe không dây','recommender-tai-nghe-khong-day',TRUE),
 ('00000005-0000-0000-0005-000000000006','00000003-0000-0000-0005-000000000003','Phụ kiện âm thanh','recommender-phu-kien-am-thanh',TRUE),
 ('00000005-0000-0000-0005-000000000007','00000003-0000-0000-0005-000000000008','Giày chạy bộ','recommender-giay-chay-bo',TRUE),
 ('00000005-0000-0000-0005-000000000008','00000003-0000-0000-0005-000000000008','Phụ kiện chạy bộ','recommender-phu-kien-chay-bo',TRUE),
 ('00000005-0000-0000-0005-000000000009','00000003-0000-0000-0005-000000000001','Danh mục thử nghiệm không hoạt động 1','recommender-inactive-category-1',FALSE),
 ('00000005-0000-0000-0005-000000000010','00000003-0000-0000-0005-000000000008','Danh mục thử nghiệm không hoạt động 2','recommender-inactive-category-2',FALSE)
ON CONFLICT (id) DO NOTHING;

-- Dedicated shops for eligibility test cases; never change the existing demo shops.
INSERT INTO shops (
    id, owner_id, name, slug, description, status, is_on_vacation,
    created_at, updated_at
)
SELECT
    ('00000005-0000-0000-0004-' || lpad(n::text, 12, '0'))::uuid,
    ('00000005-0000-0000-0001-' || lpad(n::text, 12, '0'))::uuid,
    'Gian hàng kiểm thử recommender ' || n,
    'recommender-test-shop-' || n,
    'Gian hàng tổng hợp giả lập dành cho kiểm thử lọc recommendation.',
    CASE WHEN n IN (1,2) THEN 'inactive' ELSE 'active' END,
    n IN (3,4),
    NOW() - INTERVAL '100 days', NOW() - INTERVAL '1 day'
FROM generate_series(1,4) AS g(n)
ON CONFLICT (id) DO NOTHING;

-- Store a deterministic product/variant plan for use by later statements.
CREATE TEMP TABLE _recommender_seed_products (
    product_num INTEGER PRIMARY KEY,
    group_num INTEGER NOT NULL,
    local_num INTEGER NOT NULL,
    product_id UUID NOT NULL,
    shop_id UUID NOT NULL,
    category_id UUID NOT NULL,
    brand_id UUID NOT NULL,
    product_name TEXT NOT NULL,
    product_description TEXT NOT NULL,
    product_status TEXT NOT NULL,
    variant_num INTEGER NOT NULL,
    variant_id UUID NOT NULL,
    sku TEXT NOT NULL,
    unit_price NUMERIC(18,2) NOT NULL,
    attributes JSON NOT NULL,
    variant_active BOOLEAN NOT NULL,
    quantity_on_hand INTEGER NOT NULL,
    quantity_reserved INTEGER NOT NULL
) ON COMMIT DROP;

INSERT INTO _recommender_seed_products
SELECT
    n,
    ((n - 1) % 8) + 1 AS group_num,
    ((n - 1) / 8) + 1 AS local_num,
    ('00000005-0000-0000-0007-' || lpad(n::text, 12, '0'))::uuid,
    CASE
      WHEN n = 99 THEN '00000005-0000-0000-0004-000000000001'::uuid
      WHEN n BETWEEN 104 AND 105 THEN '00000005-0000-0000-0004-000000000002'::uuid
      WHEN n BETWEEN 106 AND 107 THEN '00000005-0000-0000-0004-000000000003'::uuid
      WHEN n = 108 THEN '00000005-0000-0000-0004-000000000004'::uuid
      ELSE ('00000003-0000-0000-0004-' || lpad((((((n - 1) % 8)) + 1))::text, 12, '0'))::uuid
    END,
    CASE
      WHEN n = 102 THEN '00000005-0000-0000-0005-000000000009'::uuid
      WHEN n = 103 THEN '00000005-0000-0000-0005-000000000010'::uuid
      ELSE ('00000005-0000-0000-0005-' || lpad((((n - 1) % 8 + 1))::text, 12, '0'))::uuid
    END,
    ('00000003-0000-0000-0006-' || lpad((((n - 1) % 10 + 1))::text, 12, '0'))::uuid,
    CASE ((n - 1) % 8) + 1
      WHEN 1 THEN 'Điện thoại thông minh DemoPhone ' || lpad((((n - 1) / 8) + 1)::text, 2, '0')
      WHEN 2 THEN 'Ốp lưng điện thoại bảo vệ DemoCase ' || lpad((((n - 1) / 8) + 1)::text, 2, '0')
      WHEN 3 THEN 'Laptop văn phòng DemoBook ' || lpad((((n - 1) / 8) + 1)::text, 2, '0')
      WHEN 4 THEN 'Chuột máy tính không dây DemoMouse ' || lpad((((n - 1) / 8) + 1)::text, 2, '0')
      WHEN 5 THEN 'Tai nghe không dây DemoSound ' || lpad((((n - 1) / 8) + 1)::text, 2, '0')
      WHEN 6 THEN 'Bao đựng và phụ kiện âm thanh DemoAudio ' || lpad((((n - 1) / 8) + 1)::text, 2, '0')
      WHEN 7 THEN 'Giày chạy bộ nhẹ DemoRun ' || lpad((((n - 1) / 8) + 1)::text, 2, '0')
      ELSE 'Tất và phụ kiện chạy bộ DemoSport ' || lpad((((n - 1) / 8) + 1)::text, 2, '0')
    END,
    CASE ((n - 1) % 8) + 1
      WHEN 1 THEN 'Điện thoại thông minh dùng hằng ngày, màn hình sắc nét, pin bền, kết nối nhanh và thiết kế gọn nhẹ. Mẫu ' || (((n - 1) / 8) + 1)
      WHEN 2 THEN 'Ốp lưng điện thoại chống trầy xước, viền chống va đập, bề mặt bám tay. Tương thích dòng DemoPhone và hỗ trợ sạc tiện lợi. Mẫu ' || (((n - 1) / 8) + 1)
      WHEN 3 THEN 'Laptop văn phòng cho học tập và làm việc, bộ xử lý tiết kiệm điện, bộ nhớ nhanh, bàn phím thoải mái và màn hình chống chói. Mẫu ' || (((n - 1) / 8) + 1)
      WHEN 4 THEN 'Chuột máy tính không dây cho laptop, cảm biến chính xác, kết nối ổn định, thiết kế công thái học và thời lượng pin dài. Mẫu ' || (((n - 1) / 8) + 1)
      WHEN 5 THEN 'Tai nghe không dây có âm thanh rõ, micro đàm thoại, đệm tai êm và kết nối Bluetooth ổn định. Mẫu ' || (((n - 1) / 8) + 1)
      WHEN 6 THEN 'Bao đựng tai nghe và phụ kiện âm thanh nhỏ gọn, lớp lót mềm, bảo vệ khi di chuyển và phù hợp thiết bị DemoSound. Mẫu ' || (((n - 1) / 8) + 1)
      WHEN 7 THEN 'Giày chạy bộ đường bằng, thân vải mesh thoáng khí, đế cao su bám đường, đệm EVA nhẹ, phù hợp luyện tập hằng ngày. Mẫu ' || (((n - 1) / 8) + 1)
      ELSE 'Tất thể thao và phụ kiện chạy bộ, vải co giãn thấm hút, hỗ trợ vận động đường dài và phù hợp sử dụng cùng giày chạy bộ. Mẫu ' || (((n - 1) / 8) + 1)
    END,
    CASE
      WHEN n = 97 THEN 'draft'
      WHEN n = 98 THEN 'rejected'
      ELSE 'approved'
    END,
    CASE WHEN n BETWEEN 1 AND 96 THEN 2 ELSE 1 END,
    ('00000005-0000-0000-0009-' || lpad((n * 2 - 1)::text, 12, '0'))::uuid,
    'MLREC-SKU-' || lpad(n::text, 4, '0') || '-A',
    CASE ((n - 1) % 8) + 1
      WHEN 1 THEN (6500000 + (((n - 1) / 8) * 250000))::numeric(18,2)
      WHEN 2 THEN (180000 + (((n - 1) / 8) * 15000))::numeric(18,2)
      WHEN 3 THEN (14500000 + (((n - 1) / 8) * 500000))::numeric(18,2)
      WHEN 4 THEN (350000 + (((n - 1) / 8) * 25000))::numeric(18,2)
      WHEN 5 THEN (950000 + (((n - 1) / 8) * 50000))::numeric(18,2)
      WHEN 6 THEN (120000 + (((n - 1) / 8) * 10000))::numeric(18,2)
      WHEN 7 THEN (1250000 + (((n - 1) / 8) * 75000))::numeric(18,2)
      ELSE (90000 + (((n - 1) / 8) * 8000))::numeric(18,2)
    END,
    CASE ((n - 1) % 8) + 1
      WHEN 1 THEN json_build_object('dung_luong', (128 + (((n - 1) / 8) % 4) * 64)::text || ' GB', 'mau_sac', (ARRAY['đen','xanh','bạc'])[((n - 1) / 8) % 3 + 1], 'loai', 'điện thoại')
      WHEN 2 THEN json_build_object('chat_lieu', 'silicone mềm', 'tuong_thich', 'DemoPhone', 'mau_sac', (ARRAY['đen','xanh','trong'])[((n - 1) / 8) % 3 + 1])
      WHEN 3 THEN json_build_object('ram', (8 + (((n - 1) / 8) % 3) * 8)::text || ' GB', 'luu_tru', '512 GB SSD', 'loai', 'laptop văn phòng')
      WHEN 4 THEN json_build_object('ket_noi', 'không dây 2.4 GHz', 'cam_bien', 'quang học', 'loai', 'chuột máy tính')
      WHEN 5 THEN json_build_object('ket_noi', 'Bluetooth', 'thoi_luong_pin', (20 + (((n - 1) / 8) % 5) * 4)::text || ' giờ', 'loai', 'tai nghe')
      WHEN 6 THEN json_build_object('chat_lieu', 'vải chống sốc', 'tuong_thich', 'DemoSound', 'loai', 'phụ kiện âm thanh')
      WHEN 7 THEN json_build_object('chat_lieu', 'vải mesh', 'dem', 'EVA', 'size', (38 + (((n - 1) / 8) % 5))::text, 'loai', 'giày chạy bộ')
      ELSE json_build_object('chat_lieu', 'cotton co giãn', 'size', (38 + (((n - 1) / 8) % 5))::text, 'loai', 'tất chạy bộ')
    END,
    CASE WHEN n IN (100,108) THEN FALSE ELSE TRUE END,
    CASE WHEN n = 101 THEN 0 ELSE 24 + (n % 30) END,
    CASE WHEN n = 101 THEN 0 WHEN n % 9 = 0 THEN 2 ELSE 0 END
FROM generate_series(1,108) AS g(n);

-- All products get their parent product row. The 12 excluded cases cover:
-- draft (97), rejected (98), inactive shop (99), inactive variant (100),
-- zero stock (101), inactive categories (102..103), inactive shops (104..105),
-- vacation shops (106..107), and no active variants (108).
INSERT INTO products (
    id, shop_id, category_id, brand_id, name, slug, description, status,
    published_at, created_at, updated_at
)
SELECT product_id, shop_id, category_id, brand_id, product_name,
       'recommender-recommendation-' || lpad(product_num::text, 4, '0'),
       product_description, product_status,
       CASE WHEN product_status = 'approved' THEN NOW() - INTERVAL '90 days' ELSE NULL END,
       NOW() - INTERVAL '100 days', NOW() - INTERVAL '1 day'
FROM _recommender_seed_products
ON CONFLICT (id) DO NOTHING;

-- 96 recommendation-eligible products have two variants each; excluded cases
-- have one. Variants are deterministic and attributes are valid JSON.
INSERT INTO product_variants (id, product_id, sku, price, attributes, is_active)
SELECT variant_id, product_id, sku, unit_price, attributes, variant_active
FROM _recommender_seed_products
UNION ALL
SELECT ('00000005-0000-0000-0009-' || lpad((product_num * 2)::text, 12, '0'))::uuid,
       product_id,
       'MLREC-SKU-' || lpad(product_num::text, 4, '0') || '-B',
       unit_price + 10000,
       (attributes::jsonb || jsonb_build_object('mau_sac', 'trắng'))::json,
       TRUE
FROM _recommender_seed_products
WHERE product_num <= 96
ON CONFLICT (id) DO NOTHING;

-- Inventory for every seeded variant; the inactive/zero-stock scenarios are
-- intentional test cases, not malformed foreign-key data.
INSERT INTO inventories (
    id, variant_id, quantity_on_hand, quantity_reserved, created_at, updated_at
)
SELECT ('00000005-0000-0000-0011-' || lpad((product_num * 2 - 1)::text, 12, '0'))::uuid,
       variant_id, quantity_on_hand, quantity_reserved,
       NOW() - INTERVAL '100 days', NOW() - INTERVAL '1 day'
FROM _recommender_seed_products
UNION ALL
SELECT ('00000005-0000-0000-0011-' || lpad((product_num * 2)::text, 12, '0'))::uuid,
       ('00000005-0000-0000-0009-' || lpad((product_num * 2)::text, 12, '0'))::uuid,
       quantity_on_hand, quantity_reserved,
       NOW() - INTERVAL '100 days', NOW() - INTERVAL '1 day'
FROM _recommender_seed_products
WHERE product_num <= 96
ON CONFLICT (variant_id) DO NOTHING;

-- Marketplace checkout plan. Each basket uses a recurring complementary pair:
-- phone/case, laptop/mouse, headphones/case, running shoes/socks. Checkout IDs
-- are the basket key, and each item is placed under its owning shop order.
CREATE TEMP TABLE _recommender_seed_orders (
    order_num INTEGER PRIMARY KEY,
    order_id UUID NOT NULL,
    user_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    order_status TEXT NOT NULL,
    product_a_num INTEGER NOT NULL,
    product_b_num INTEGER NOT NULL,
    product_c_num INTEGER,
    status_a TEXT NOT NULL,
    status_b TEXT NOT NULL
) ON COMMIT DROP;

INSERT INTO _recommender_seed_orders
SELECT
    n,
    ('00000005-0000-0000-0020-' || lpad(n::text, 12, '0'))::uuid,
    ('00000005-0000-0000-0001-' || lpad((CASE
      WHEN n <= 320 THEN (((n - 1) % 60) + 1)
      WHEN n <= 340 THEN 61 + ((n - 321) % 10)
      ELSE 71 + ((n - 341) % 10)
    END)::text, 12, '0'))::uuid,
    date_trunc('day', NOW()) - INTERVAL '90 days' + (n % 80) * INTERVAL '1 day',
    CASE
      WHEN n <= 320 THEN 'COMPLETED'
      WHEN n <= 340 THEN 'COMPLETED'
      WHEN n <= 348 THEN 'CANCELLED'
      WHEN n <= 360 THEN 'PENDING'
      WHEN n <= 380 THEN 'IN_PROGRESS'
      WHEN n <= 392 THEN 'IN_PROGRESS'
      ELSE 'CANCELLED'
    END,
    (((((n - 1) / 4) % 12)) * 8) + (((((n - 1) % 4) * 2) + 1)),
    (((((n - 1) / 4) % 12)) * 8) + (((((n - 1) % 4) * 2) + 2)),
    CASE WHEN n % 5 = 0 THEN (((((n - 1) / 4) % 12 + 1) % 12) * 8) + (((((n - 1) % 4) * 2) + 1)) ELSE NULL END,
    CASE
      WHEN n <= 320 THEN 'DELIVERED'
      WHEN n <= 340 THEN 'DELIVERED'
      WHEN n <= 348 THEN 'CANCELLED'
      WHEN n <= 360 THEN 'PENDING'
      WHEN n <= 368 THEN 'CONFIRMED'
      WHEN n <= 380 THEN 'PROCESSING'
      WHEN n <= 392 THEN 'SHIPPED'
      ELSE 'CANCELLED'
    END,
    CASE
      WHEN n <= 320 THEN 'DELIVERED'
      WHEN n <= 340 THEN 'CANCELLED'
      WHEN n <= 348 THEN 'CANCELLED'
      WHEN n <= 360 THEN 'PENDING'
      WHEN n <= 368 THEN 'CONFIRMED'
      WHEN n <= 380 THEN 'PROCESSING'
      WHEN n <= 392 THEN 'SHIPPED'
      ELSE 'CANCELLED'
    END
FROM generate_series(1,400) AS g(n);

-- Orders: 1..320 complete delivered, 321..340 mixed (one delivered and one
-- cancelled shop order), and 341..400 have no delivered shop order.
INSERT INTO orders (
    id, order_number, user_id, status, total_amount, shipping_address_snapshot,
    idempotency_key, checkout_request_hash, shipping_amount, shipping_policy,
    created_at, updated_at
)
SELECT order_id,
       'MLREC-ORD-' || lpad(order_num::text, 6, '0'),
       user_id, order_status,
       totals.total_amount,
       json_build_object(
         'recipient_name', 'Khách thử nghiệm recommender',
         'recipient_phone', '0985000000',
         'province', 'TP. Hồ Chí Minh', 'district', 'Quận thử nghiệm',
         'ward', 'Phường thử nghiệm', 'address_line', 'Địa chỉ giả lập recommender ' || order_num
       ),
       ('00000005-0000-0000-0099-' || lpad(order_num::text, 12, '0'))::uuid,
       md5('recommender_recommendation_checkout_' || order_num::text),
       0.00, 'FREE_SHIPPING', created_at, created_at + INTERVAL '2 days'
FROM _recommender_seed_orders seeded
CROSS JOIN LATERAL (
    SELECT COALESCE(SUM(
        p.unit_price * CASE
          WHEN line.line_num = 1 AND seeded.order_num % 11 = 0 THEN 2
          ELSE 1
        END
    ), 0)::numeric(18,2) AS total_amount
    FROM (VALUES
      (1, seeded.product_a_num),
      (2, seeded.product_b_num),
      (3, CASE WHEN seeded.order_num <= 340 THEN seeded.product_c_num ELSE NULL END)
    ) AS line(line_num, product_num)
    JOIN _recommender_seed_products p ON p.product_num = line.product_num
) totals
ON CONFLICT (id) DO NOTHING;

-- Add one shop-order per purchased shop. All orders pair adjacent shop groups;
-- mixed orders mark the first shop delivered and the second cancelled.
CREATE TEMP TABLE _recommender_seed_shop_orders (
    order_num INTEGER NOT NULL,
    part_num INTEGER NOT NULL,
    shop_order_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    shop_id UUID NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
) ON COMMIT DROP;

INSERT INTO _recommender_seed_shop_orders
SELECT o.order_num, part.part_num,
       ('00000005-0000-0000-0021-' || lpad((o.order_num * 2 - 2 + part.part_num)::text, 12, '0'))::uuid,
       o.order_id,
       ('00000003-0000-0000-0004-' || lpad(part.group_num::text, 12, '0'))::uuid,
       CASE
         WHEN o.order_num BETWEEN 301 AND 340 AND part.part_num = 2 THEN 'CANCELLED'
         ELSE o.status_a
       END,
       o.created_at
FROM _recommender_seed_orders o
CROSS JOIN LATERAL (
    VALUES
      (1, ((o.product_a_num - 1) % 8) + 1),
      (2, ((o.product_b_num - 1) % 8) + 1)
) AS part(part_num, group_num)
WHERE o.order_num <= 400
ON CONFLICT (shop_order_id) DO NOTHING;

INSERT INTO shop_orders (
    id, order_id, shop_id, status, subtotal_amount, created_at, updated_at
)
SELECT so.shop_order_id, so.order_id, so.shop_id, so.status,
       COALESCE(SUM(
         CASE WHEN so.part_num = 1 THEN p_a.unit_price ELSE p_b.unit_price END
       ), 0),
       so.created_at,
       so.created_at + CASE WHEN so.status = 'DELIVERED' THEN INTERVAL '2 days' ELSE INTERVAL '1 day' END
FROM _recommender_seed_shop_orders so
JOIN _recommender_seed_orders o ON o.order_num = so.order_num
JOIN _recommender_seed_products p_a ON p_a.product_num = o.product_a_num
JOIN _recommender_seed_products p_b ON p_b.product_num = o.product_b_num
GROUP BY so.shop_order_id, so.order_id, so.shop_id, so.status, so.created_at,
         so.part_num, p_a.unit_price, p_b.unit_price
ON CONFLICT (id) DO NOTHING;

-- Put one line for each side of the co-purchase pair into its own seller order.
-- A third occasional item adds realistic variation without breaking the pair.
INSERT INTO order_items (
    id, shop_order_id, product_id, variant_id, product_name, sku_snapshot,
    attributes_snapshot, unit_price, quantity, total_amount
)
SELECT
    ('00000005-0000-0000-0022-' || lpad((o.order_num * 4 - 4 + line.line_num)::text, 12, '0'))::uuid,
    so.shop_order_id,
    p.product_id,
    p.variant_id,
    p.product_name,
    p.sku,
    p.attributes,
    p.unit_price,
    CASE WHEN o.order_num % 11 = 0 AND line.line_num = 1 THEN 2 ELSE 1 END,
    p.unit_price * CASE WHEN o.order_num % 11 = 0 AND line.line_num = 1 THEN 2 ELSE 1 END
FROM _recommender_seed_orders o
JOIN LATERAL (
    VALUES (1, o.product_a_num), (2, o.product_b_num)
) AS line(line_num, product_num) ON TRUE
JOIN _recommender_seed_shop_orders so
  ON so.order_num = o.order_num AND so.part_num = line.line_num
JOIN _recommender_seed_products p ON p.product_num = line.product_num
ON CONFLICT (id) DO NOTHING;

INSERT INTO order_items (
    id, shop_order_id, product_id, variant_id, product_name, sku_snapshot,
    attributes_snapshot, unit_price, quantity, total_amount
)
SELECT
    ('00000005-0000-0000-0022-' || lpad((o.order_num * 4 - 1)::text, 12, '0'))::uuid,
    so.shop_order_id,
    p.product_id,
    p.variant_id,
    p.product_name,
    p.sku,
    p.attributes,
    p.unit_price,
    1,
    p.unit_price
FROM _recommender_seed_orders o
JOIN _recommender_seed_products p ON p.product_num = o.product_c_num
JOIN _recommender_seed_shop_orders so
  ON so.order_num = o.order_num
 AND so.part_num = 1
 AND so.status = 'DELIVERED'
WHERE o.product_c_num IS NOT NULL
  AND o.order_num <= 340
ON CONFLICT (id) DO NOTHING;

-- Adjust each marketplace total to the inserted line totals; shipping is free.
UPDATE orders o
SET total_amount = totals.total_amount,
    updated_at = o.updated_at
FROM (
    SELECT so.order_id, COALESCE(SUM(oi.total_amount),0)::numeric(18,2) AS total_amount
    FROM shop_orders so
    JOIN order_items oi ON oi.shop_order_id = so.id
    WHERE so.id IN (
      SELECT shop_order_id FROM _recommender_seed_shop_orders
    )
    GROUP BY so.order_id
) totals
WHERE o.id = totals.order_id;

-- Make shop-order subtotals match their own order lines.
UPDATE shop_orders so
SET subtotal_amount = totals.subtotal_amount
FROM (
    SELECT oi.shop_order_id, SUM(oi.total_amount)::numeric(18,2) AS subtotal_amount
    FROM order_items oi
    WHERE oi.shop_order_id IN (SELECT shop_order_id FROM _recommender_seed_shop_orders)
    GROUP BY oi.shop_order_id
) totals
WHERE so.id = totals.shop_order_id;

-- State history and shipment rows make the delivered seed auditable and coherent.
INSERT INTO order_status_histories (
    id, shop_order_id, changed_by, old_status, new_status, changed_at
)
SELECT
    ('00000005-0000-0000-0023-' || lpad((order_num * 2 - 2 + part_num)::text, 12, '0'))::uuid,
    shop_order_id,
    ('00000003-0000-0000-0001-000000000002')::uuid,
    'PENDING', status,
    CASE WHEN status = 'DELIVERED' THEN created_at + INTERVAL '2 days' ELSE created_at + INTERVAL '1 day' END
FROM _recommender_seed_shop_orders
ON CONFLICT (id) DO NOTHING;

INSERT INTO shipments (
    id, shop_order_id, tracking_number, carrier, status, created_at, updated_at
)
SELECT
    ('00000005-0000-0000-0024-' || lpad((order_num * 2 - 2 + part_num)::text, 12, '0'))::uuid,
    shop_order_id,
    'MLREC-TRACK-' || lpad(order_num::text, 6, '0') || '-' || part_num,
    'Demo Express',
    CASE WHEN status = 'DELIVERED' THEN 'DELIVERED' ELSE status END,
    created_at,
    CASE WHEN status = 'DELIVERED' THEN created_at + INTERVAL '2 days' ELSE created_at + INTERVAL '1 day' END
FROM _recommender_seed_shop_orders
WHERE status IN ('DELIVERED','SHIPPED')
ON CONFLICT (id) DO NOTHING;

-- COD is intentionally left pending, including after delivery, per backend policy.
INSERT INTO payments (id, order_id, method, amount, status, created_at, updated_at)
SELECT
    ('00000005-0000-0000-0025-' || lpad(order_num::text, 12, '0'))::uuid,
    o.id,
    'COD',
    o.total_amount,
    'PENDING',
    seeded.created_at,
    seeded.created_at + INTERVAL '1 day'
FROM _recommender_seed_orders seeded
JOIN orders o ON o.id = seeded.order_id
ON CONFLICT (id) DO NOTHING;

-- Add one visible review for each delivered order item in this seed. Reviews
-- must belong to the same customer and product as the delivered purchase, and
-- order_item_id is unique, so this remains safe on repeated runs.
INSERT INTO product_reviews (
    id, user_id, product_id, order_item_id, rating, comment, status,
    created_at, updated_at
)
SELECT
    ('00000005-0000-0000-0026-' || substr(oi.id::text, 25, 12))::uuid,
    o.user_id,
    oi.product_id,
    oi.id,
    CASE WHEN (substr(oi.id::text, 25, 12)::bigint % 7) = 0 THEN 3
         WHEN (substr(oi.id::text, 25, 12)::bigint % 4) = 0 THEN 4
         ELSE 5
    END,
    CASE
      WHEN (substr(oi.id::text, 25, 12)::bigint % 7) = 0
        THEN 'Sản phẩm dùng ổn, chất lượng phù hợp mô tả. Đây là đánh giá dữ liệu demo.'
      WHEN (substr(oi.id::text, 25, 12)::bigint % 4) = 0
        THEN 'Sản phẩm đúng nhu cầu, đóng gói cẩn thận. Đây là đánh giá dữ liệu demo.'
      ELSE 'Hài lòng với sản phẩm, chất lượng và thông tin mô tả. Đây là đánh giá dữ liệu demo.'
    END,
    'visible',
    so.updated_at + INTERVAL '1 day',
    so.updated_at + INTERVAL '1 day'
FROM order_items oi
JOIN shop_orders so ON so.id = oi.shop_order_id
JOIN orders o ON o.id = so.order_id
WHERE oi.id::text LIKE '00000005-0000-0000-0022-%'
  AND so.status = 'DELIVERED'
ON CONFLICT (order_item_id) DO NOTHING;

-- Summary checks: fail and roll back if the seed's intended shape was not made.
DO $$
DECLARE
    seeded_products INTEGER;
    seeded_orders INTEGER;
    delivered_checkouts INTEGER;
    delivered_pairs INTEGER;
    seeded_reviews INTEGER;
    reviewed_eligible_products INTEGER;
BEGIN
    SELECT COUNT(*) INTO seeded_products
    FROM products
    WHERE id BETWEEN '00000005-0000-0000-0007-000000000001'::uuid
                 AND '00000005-0000-0000-0007-000000000108'::uuid;
    IF seeded_products <> 108 THEN
        RAISE EXCEPTION 'recommender seed expected 108 products, found %', seeded_products;
    END IF;

    SELECT COUNT(*) INTO seeded_orders
    FROM orders
    WHERE id BETWEEN '00000005-0000-0000-0020-000000000001'::uuid
                 AND '00000005-0000-0000-0020-000000000400'::uuid;
    IF seeded_orders <> 400 THEN
        RAISE EXCEPTION 'recommender seed expected 400 orders, found %', seeded_orders;
    END IF;

    SELECT COUNT(DISTINCT so.order_id) INTO delivered_checkouts
    FROM shop_orders so
    JOIN orders o ON o.id = so.order_id
    WHERE o.id BETWEEN '00000005-0000-0000-0020-000000000001'::uuid
                   AND '00000005-0000-0000-0020-000000000400'::uuid
      AND so.status = 'DELIVERED';
    IF delivered_checkouts <> 340 THEN
        RAISE EXCEPTION 'recommender seed expected 340 checkouts with delivered items, found %', delivered_checkouts;
    END IF;

    IF EXISTS (
      SELECT 1
      FROM orders o
      JOIN shop_orders so ON so.order_id = o.id
      WHERE o.id BETWEEN '00000005-0000-0000-0020-000000000001'::uuid
                     AND '00000005-0000-0000-0020-000000000400'::uuid
      GROUP BY o.id
      HAVING o.total_amount <> SUM(so.subtotal_amount)
    ) THEN
      RAISE EXCEPTION 'recommender seed has marketplace totals that differ from shop-order subtotals';
    END IF;

    SELECT COUNT(*) INTO delivered_pairs
    FROM (
      SELECT so.order_id
      FROM shop_orders so
      JOIN order_items oi ON oi.shop_order_id = so.id
      WHERE so.order_id BETWEEN '00000005-0000-0000-0020-000000000001'::uuid
                            AND '00000005-0000-0000-0020-000000000340'::uuid
        AND so.status = 'DELIVERED'
      GROUP BY so.order_id
      HAVING COUNT(DISTINCT oi.product_id) >= 2
    ) pairs;
    IF delivered_pairs < 300 THEN
        RAISE EXCEPTION 'recommender seed expected at least 300 delivered baskets with pairs, found %', delivered_pairs;
    END IF;

    -- Enforce product/variant ownership so no order line points across products.
    SELECT COUNT(*) INTO seeded_reviews
    FROM product_reviews r
    JOIN order_items oi ON oi.id = r.order_item_id
    WHERE oi.id::text LIKE '00000005-0000-0000-0022-%'
      AND r.status = 'visible';
    IF seeded_reviews < 300 THEN
      RAISE EXCEPTION 'recommender seed expected at least 300 visible reviews, found %', seeded_reviews;
    END IF;

    SELECT COUNT(DISTINCT r.product_id) INTO reviewed_eligible_products
    FROM product_reviews r
    JOIN products p ON p.id = r.product_id
    WHERE r.status = 'visible'
      AND r.product_id BETWEEN '00000005-0000-0000-0007-000000000001'::uuid
                           AND '00000005-0000-0000-0007-000000000096'::uuid;
    IF reviewed_eligible_products <> 96 THEN
      RAISE EXCEPTION 'recommender seed expected visible reviews on all 96 eligible products, found %', reviewed_eligible_products;
    END IF;

    IF EXISTS (
      SELECT 1
      FROM order_items oi
      JOIN products p ON p.id = oi.product_id
      JOIN product_variants v ON v.id = oi.variant_id
      WHERE oi.id BETWEEN '00000005-0000-0000-0022-000000000001'::uuid
                      AND '00000005-0000-0000-0022-000000000999'::uuid
        AND p.id <> v.product_id
    ) THEN
      RAISE EXCEPTION 'recommender seed contains an order item whose variant belongs to another product';
    END IF;
END $$;

COMMIT;
