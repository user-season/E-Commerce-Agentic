-- PostgreSQL demo mock seed: 50 users, 420 products, and comprehensive data for all active schema tables.
-- Designed to run automatically on fresh database initialization via /docker-entrypoint-initdb.d.
-- Schema is fully aligned with Alembic revisions (0001 through 0004).
-- Demo password for all accounts: Password123!
-- Argon2id hash carried forward from 02-init_mock.sql.

BEGIN;

-- Ensure schema additions from Alembic revisions 0003 & 0004 are present if running against an older base DDL
ALTER TABLE orders ADD COLUMN IF NOT EXISTS idempotency_key UUID;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS checkout_request_hash VARCHAR(64);
ALTER TABLE orders ADD COLUMN IF NOT EXISTS shipping_amount NUMERIC(18,2) NOT NULL DEFAULT 0;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS shipping_policy VARCHAR(30) NOT NULL DEFAULT 'FREE_SHIPPING';
CREATE UNIQUE INDEX IF NOT EXISTS uq_orders_user_checkout_key ON orders(user_id, idempotency_key);

CREATE TABLE IF NOT EXISTS shop_conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES shops(id),
    customer_id UUID NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_shop_conversations_shop_id UNIQUE (shop_id, customer_id)
);
CREATE INDEX IF NOT EXISTS ix_shop_conversations_shop_id ON shop_conversations(shop_id);
CREATE INDEX IF NOT EXISTS ix_shop_conversations_customer_id ON shop_conversations(customer_id);

CREATE TABLE IF NOT EXISTS shop_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES shop_conversations(id) ON DELETE CASCADE,
    sender_id UUID NOT NULL REFERENCES users(id),
    body TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_shop_messages_conversation_id ON shop_messages(conversation_id);
CREATE INDEX IF NOT EXISTS ix_shop_messages_sender_id ON shop_messages(sender_id);

-- -----------------------------------------------------------------------------
-- 1. ROLES & PERMISSIONS
-- -----------------------------------------------------------------------------
INSERT INTO roles (id, code, name) VALUES
  ('00000003-0000-0000-0002-000000000001', 'SUPER_ADMIN', 'Quản trị viên cấp cao'),
  ('00000003-0000-0000-0002-000000000002', 'ADMIN', 'Quản trị viên hệ thống'),
  ('00000003-0000-0000-0002-000000000003', 'SELLER', 'Chủ gian hàng'),
  ('00000003-0000-0000-0002-000000000004', 'STAFF', 'Nhân viên hỗ trợ'),
  ('00000003-0000-0000-0002-000000000005', 'CUSTOMER', 'Khách hàng mua sắm')
ON CONFLICT (code) DO NOTHING;

INSERT INTO permissions (id, code, description) VALUES
  ('00000003-0000-0000-0003-000000000001', 'user:read', 'Xem danh sách và chi tiết người dùng'),
  ('00000003-0000-0000-0003-000000000002', 'user:write', 'Chỉnh sửa và cập nhật người dùng'),
  ('00000003-0000-0000-0003-000000000003', 'shop:read', 'Xem thông tin cửa hàng'),
  ('00000003-0000-0000-0003-000000000004', 'shop:write', 'Quản lý thông tin cửa hàng'),
  ('00000003-0000-0000-0003-000000000005', 'product:read', 'Xem thông tin sản phẩm'),
  ('00000003-0000-0000-0003-000000000006', 'product:write', 'Thêm và sửa sản phẩm'),
  ('00000003-0000-0000-0003-000000000007', 'order:read', 'Xem đơn hàng'),
  ('00000003-0000-0000-0003-000000000008', 'order:write', 'Tạo và cập nhật đơn hàng'),
  ('00000003-0000-0000-0003-000000000009', 'review:write', 'Đánh giá sản phẩm')
ON CONFLICT (code) DO NOTHING;

INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id
FROM (VALUES
  ('SUPER_ADMIN','user:read'), ('SUPER_ADMIN','user:write'),
  ('SUPER_ADMIN','shop:read'), ('SUPER_ADMIN','shop:write'),
  ('SUPER_ADMIN','product:read'), ('SUPER_ADMIN','product:write'),
  ('SUPER_ADMIN','order:read'), ('SUPER_ADMIN','order:write'),
  ('ADMIN','user:read'), ('ADMIN','shop:read'), ('ADMIN','product:read'), ('ADMIN','order:read'),
  ('SELLER','shop:read'), ('SELLER','shop:write'), ('SELLER','product:read'), ('SELLER','product:write'), ('SELLER','order:read'),
  ('STAFF','shop:read'), ('STAFF','product:read'), ('STAFF','order:read'),
  ('CUSTOMER','product:read'), ('CUSTOMER','order:read'), ('CUSTOMER','order:write'), ('CUSTOMER','review:write')
) AS x(role_code, permission_code)
JOIN roles r ON r.code = x.role_code
JOIN permissions p ON p.code = x.permission_code
ON CONFLICT (role_id, permission_id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 2. 50 USERS
-- Distribution:
--   User 1: Super Admin
--   Users 2-3: Admins (2)
--   Users 4-13: Sellers (10)
--   Users 14-18: Staff members (5)
--   Users 19-50: Customers (32)
-- -----------------------------------------------------------------------------
WITH user_raw AS (
  SELECT n,
         ('00000003-0000-0000-0001-' || lpad(n::text, 12, '0'))::uuid AS id,
         CASE
           WHEN n = 1 THEN 'mock.superadmin@naoh.com'
           WHEN n = 2 THEN 'mock.admin1@naoh.com'
           WHEN n = 3 THEN 'mock.admin2@naoh.com'
           WHEN n BETWEEN 4 AND 13 THEN 'mock.seller' || (n - 3)::text || '@naoh.com'
           WHEN n BETWEEN 14 AND 18 THEN 'mock.staff' || (n - 13)::text || '@naoh.com'
           ELSE 'mock.customer' || (n - 18)::text || '@naoh.com'
         END AS email,
         '0981' || lpad(n::text, 6, '0') AS phone,
         CASE
           WHEN n = 1 THEN 'Nguyễn Văn Toàn (SuperAdmin)'
           WHEN n = 2 THEN 'Trần Thị Thu Thảo (Admin)'
           WHEN n = 3 THEN 'Lê Minh Tuấn (Admin)'
           WHEN n BETWEEN 4 AND 13 THEN
             'Chủ shop ' || (n - 3) || ' - ' ||
             (ARRAY['Nguyễn Văn An','Trần Quang Huy','Lê Hoàng Nam','Phạm Đức Thịnh','Hoàng Minh Khang','Huỳnh Ngọc Bảo','Vũ Hải Đăng','Võ Thành Đạt','Phan Quốc Hưng','Trương Gia Khiêm'])[((n - 4) % 10) + 1]
           WHEN n BETWEEN 14 AND 18 THEN
             'Nhân viên ' || (n - 13) || ' - ' ||
             (ARRAY['Đỗ Thùy Trang','Bùi Phương Linh','Đặng Quốc Anh','Ngô Kim Ngân','Dương Hữu Nghĩa'])[((n - 14) % 5) + 1]
           ELSE
             'Khách hàng ' || (n - 18) || ' - ' ||
             (ARRAY['Nguyễn','Trần','Lê','Phạm','Hoàng','Đặng','Bùi','Vũ'])[((n - 19) % 8) + 1] || ' ' ||
             (ARRAY['Văn','Thị','Thanh','Đức','Minh','Quốc','Ngọc','Hải'])[((n - 19) % 8) + 1] || ' ' ||
             (ARRAY['Hùng','Linh','Dũng','Hương','Phúc','Ngân','Sơn','Yến'])[((n - 19) % 8) + 1]
         END AS full_name
  FROM generate_series(1, 50) AS s(n)
)
INSERT INTO users (id, email, phone, password_hash, full_name, avatar_url, status, email_verified_at, created_at, updated_at)
SELECT id,
       email,
       phone,
       '$argon2id$v=19$m=65536,t=3,p=4$wij5/HQQzPArA1RgaQogcg$dazDD7SwhqHyNXiV7xPJrQF7kAs6Wxl9vVMsst/NhdI',
       full_name,
       'https://api.dicebear.com/7.x/avataaars/svg?seed=mock_user_' || n,
       'active',
       NOW() - INTERVAL '30 days',
       NOW() - make_interval(days => (60 - n)),
       NOW() - make_interval(days => (60 - n))
FROM user_raw
ON CONFLICT (id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 3. USER ROLES
-- -----------------------------------------------------------------------------
INSERT INTO user_roles (user_id, role_id)
SELECT u.user_id, r.id
FROM (
  SELECT n,
         ('00000003-0000-0000-0001-' || lpad(n::text, 12, '0'))::uuid AS user_id,
         CASE
           WHEN n = 1 THEN 'SUPER_ADMIN'
           WHEN n IN (2, 3) THEN 'ADMIN'
           WHEN n BETWEEN 4 AND 13 THEN 'SELLER'
           WHEN n BETWEEN 14 AND 18 THEN 'STAFF'
           ELSE 'CUSTOMER'
         END AS role_code
  FROM generate_series(1, 50) AS s(n)
) AS u
JOIN roles r ON r.code = u.role_code
ON CONFLICT (user_id, role_id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 4. USER ADDRESSES
-- 1 default address per customer (users 19 to 50), plus secondary addresses
-- -----------------------------------------------------------------------------
INSERT INTO user_addresses (id, user_id, recipient_name, recipient_phone, province, district, ward, address_line, is_default, created_at, updated_at)
SELECT ('00000003-0000-0000-0008-' || lpad(n::text, 12, '0'))::uuid,
       ('00000003-0000-0000-0001-' || lpad(n::text, 12, '0'))::uuid,
       u.full_name,
       u.phone,
       (ARRAY['TP. Hồ Chí Minh', 'Hà Nội', 'Đà Nẵng', 'Cần Thơ', 'Hải Phòng', 'Bình Dương', 'Đồng Nai', 'Bà Rịa - Vũng Tàu'])[((n - 19) % 8) + 1],
       (ARRAY['Quận 1', 'Quận Cầu Giấy', 'Quận Hải Châu', 'Quận Ninh Kiều', 'Quận Ngô Quyền', 'TP. Thủ Dầu Một', 'TP. Biên Hòa', 'TP. Vũng Tàu'])[((n - 19) % 8) + 1],
       (ARRAY['Phường Bến Nghé', 'Phường Dịch Vọng', 'Phường Thạch Thang', 'Phường Tân An', 'Phường Máy Tơ', 'Phường Phú Cường', 'Phường Quyết Thắng', 'Phường 1'])[((n - 19) % 8) + 1],
       'Số ' || (n * 7)::text || ' Đường ' || (ARRAY['Lê Lợi', 'Nguyễn Huệ', 'Trần Hưng Đạo', 'Hai Bà Trưng', 'Lý Tự Trọng', 'Pasteur', 'Điện Biên Phủ', 'Võ Văn Kiệt'])[((n - 19) % 8) + 1],
       TRUE,
       NOW() - INTERVAL '25 days',
       NOW() - INTERVAL '25 days'
FROM generate_series(19, 50) AS s(n)
JOIN users u ON u.id = ('00000003-0000-0000-0001-' || lpad(n::text, 12, '0'))::uuid
ON CONFLICT (id) DO NOTHING;

-- Secondary address (non-default) for customers 19 to 28
INSERT INTO user_addresses (id, user_id, recipient_name, recipient_phone, province, district, ward, address_line, is_default, created_at, updated_at)
SELECT ('00000003-0000-0000-0008-' || lpad((n + 100)::text, 12, '0'))::uuid,
       ('00000003-0000-0000-0001-' || lpad(n::text, 12, '0'))::uuid,
       u.full_name || ' (Cơ quan)',
       u.phone,
       'Hà Nội',
       'Quận Hoàn Kiếm',
       'Phường Tràng Tiền',
       'Tòa nhà văn phòng số ' || (n * 3)::text || ' Phố Tràng Tiền',
       FALSE,
       NOW() - INTERVAL '20 days',
       NOW() - INTERVAL '20 days'
FROM generate_series(19, 28) AS s(n)
JOIN users u ON u.id = ('00000003-0000-0000-0001-' || lpad(n::text, 12, '0'))::uuid
ON CONFLICT (id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 5. SHOPS
-- 10 shops owned by the 10 sellers (users 4 to 13)
-- -----------------------------------------------------------------------------
INSERT INTO shops (id, owner_id, name, slug, description, logo_url, banner_url, status, is_on_vacation, created_at, updated_at)
SELECT ('00000003-0000-0000-0004-' || lpad(n::text, 12, '0'))::uuid,
       ('00000003-0000-0000-0001-' || lpad((n + 3)::text, 12, '0'))::uuid,
       (ARRAY[
         'Công Nghệ Số TechZone',
         'Thế Giới Điện Máy Pro',
         'Thời Trang Trẻ GenZ Official',
         'Gia Dụng Thông Minh SmartHome',
         'Phụ Kiện Điện Tử CyberStore',
         'Thể Thao & Dã Ngoại ActiveLife',
         'Mỹ Phẩm & Sắc Đẹp PureGlow',
         'Nội Thất & Decor LivingSpace',
         'Sách & Văn Phòng Phẩm Minh Trí',
         'Bách Hóa Tiện Lợi DailyMart'
       ])[n],
       'mock-shop-' || lpad(n::text, 2, '0') || '-' ||
       (ARRAY['techzone','dien-may','genz','smarthome','cyberstore','activelife','pureglow','livingspace','minh-tri','dailymart'])[n],
       'Gian hàng uy tín chính hãng số ' || n || ' cung cấp đầy đủ các mặt hàng chất lượng cao cùng chế độ hậu mãi vượt trội.',
       'https://images.unsplash.com/photo-1523275335684-37898b6baf30?auto=format&fit=crop&w=800&q=80',
       'https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=1200&q=80',
       'active',
       FALSE,
       NOW() - INTERVAL '50 days',
       NOW() - INTERVAL '50 days'
FROM generate_series(1, 10) AS s(n)
ON CONFLICT (id) DO UPDATE SET
    logo_url = EXCLUDED.logo_url,
    banner_url = EXCLUDED.banner_url;

-- -----------------------------------------------------------------------------
-- 6. SHOP MEMBERS
-- Staff users (14 to 18) assigned to shops 1 to 5
-- -----------------------------------------------------------------------------
INSERT INTO shop_members (id, shop_id, user_id, role, status, created_at, updated_at)
SELECT ('00000003-0000-0000-0014-' || lpad(n::text, 12, '0'))::uuid,
       ('00000003-0000-0000-0004-' || lpad(n::text, 12, '0'))::uuid,
       ('00000003-0000-0000-0001-' || lpad((n + 13)::text, 12, '0'))::uuid,
       'STAFF',
       'active',
       NOW() - INTERVAL '40 days',
       NOW() - INTERVAL '40 days'
FROM generate_series(1, 5) AS s(n)
ON CONFLICT (shop_id, user_id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 7. SELLER APPLICATIONS
-- 12 applications: 10 approved (users 4-13), 1 pending (user 19), 1 rejected (user 20)
-- -----------------------------------------------------------------------------
INSERT INTO seller_applications (id, applicant_id, shop_name, slug, business_type, status, reviewed_by, rejection_reason, reviewed_at, created_at, updated_at)
SELECT ('00000003-0000-0000-0015-' || lpad(n::text, 12, '0'))::uuid,
       ('00000003-0000-0000-0001-' || lpad((n + 3)::text, 12, '0'))::uuid,
       s.name,
       s.slug,
       CASE WHEN n % 2 = 0 THEN 'company' ELSE 'individual' END,
       'approved',
       ('00000003-0000-0000-0001-000000000002')::uuid,
       NULL,
       NOW() - make_interval(days => (55 - n)),
       NOW() - make_interval(days => (60 - n)),
       NOW() - make_interval(days => (55 - n))
FROM generate_series(1, 10) AS series(n)
JOIN shops s ON s.id = ('00000003-0000-0000-0004-' || lpad(n::text, 12, '0'))::uuid
ON CONFLICT (id) DO NOTHING;

INSERT INTO seller_applications (id, applicant_id, shop_name, slug, business_type, status, reviewed_by, rejection_reason, reviewed_at, created_at, updated_at)
VALUES
  ('00000003-0000-0000-0015-000000000011',
   '00000003-0000-0000-0001-000000000019',
   'Tiệm Bánh Ngọt Handmade Mami',
   'mock-shop-pending-tiem-banh-mami',
   'individual',
   'pending',
   NULL, NULL, NULL,
   NOW() - INTERVAL '3 days',
   NOW() - INTERVAL '3 days'),
  ('00000003-0000-0000-0015-000000000012',
   '00000003-0000-0000-0001-000000000020',
   'Kinh Doanh Hàng Xách Tay Giá Sỉ',
   'mock-shop-rejected-hang-xach-tay',
   'individual',
   'rejected',
   '00000003-0000-0000-0001-000000000002',
   'Hồ sơ đăng ký thiếu giấy phép kinh doanh theo ngành nghề quy định.',
   NOW() - INTERVAL '2 days',
   NOW() - INTERVAL '5 days',
   NOW() - INTERVAL '2 days')
ON CONFLICT (id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 8. FOLLOWED SHOPS
-- Customers follow various shops
-- -----------------------------------------------------------------------------
INSERT INTO followed_shops (user_id, shop_id, created_at)
SELECT ('00000003-0000-0000-0001-' || lpad((19 + ((n - 1) % 32))::text, 12, '0'))::uuid,
       ('00000003-0000-0000-0004-' || lpad((((n - 1) % 10) + 1)::text, 12, '0'))::uuid,
       NOW() - make_interval(days => (30 - (n % 25)))
FROM generate_series(1, 40) AS s(n)
ON CONFLICT (user_id, shop_id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 9. CATEGORIES
-- 10 active categories
-- -----------------------------------------------------------------------------
INSERT INTO categories (id, parent_id, name, slug, is_active) VALUES
  ('00000003-0000-0000-0005-000000000001', NULL, 'Điện Thoại & Phụ Kiện', 'mock-cat-dien-thoai-phu-kien', TRUE),
  ('00000003-0000-0000-0005-000000000002', NULL, 'Máy Tính & Laptop', 'mock-cat-may-tinh-laptop', TRUE),
  ('00000003-0000-0000-0005-000000000003', NULL, 'Điện Tử & Thiết Bị Âm Thanh', 'mock-cat-dien-tu-am-thanh', TRUE),
  ('00000003-0000-0000-0005-000000000004', NULL, 'Thời Trang Nam', 'mock-cat-thoi-trang-nam', TRUE),
  ('00000003-0000-0000-0005-000000000005', NULL, 'Thời Trang Nữ', 'mock-cat-thoi-trang-nu', TRUE),
  ('00000003-0000-0000-0005-000000000006', NULL, 'Thiết Bị Gia Dụng', 'mock-cat-thiet-bi-gia-dung', TRUE),
  ('00000003-0000-0000-0005-000000000007', NULL, 'Nhà Cửa & Đời Sống', 'mock-cat-nha-cua-doi-song', TRUE),
  ('00000003-0000-0000-0005-000000000008', NULL, 'Thể Thao & Dã Ngoại', 'mock-cat-the-thao-da-ngoai', TRUE),
  ('00000003-0000-0000-0005-000000000009', NULL, 'Mỹ Phẩm & Sắc Đẹp', 'mock-cat-my-pham-sac-dep', TRUE),
  ('00000003-0000-0000-0005-000000000010', NULL, 'Sách & Văn Phòng Phẩm', 'mock-cat-sach-van-phong-pham', TRUE)
ON CONFLICT (id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 10. BRANDS
-- 10 recognizable brands
-- -----------------------------------------------------------------------------
INSERT INTO brands (id, name, slug) VALUES
  ('00000003-0000-0000-0006-000000000001', 'Apple Mock', 'mock-brand-apple'),
  ('00000003-0000-0000-0006-000000000002', 'Samsung Mock', 'mock-brand-samsung'),
  ('00000003-0000-0000-0006-000000000003', 'Sony Mock', 'mock-brand-sony'),
  ('00000003-0000-0000-0006-000000000004', 'Xiaomi Mock', 'mock-brand-xiaomi'),
  ('00000003-0000-0000-0006-000000000005', 'Asus Mock', 'mock-brand-asus'),
  ('00000003-0000-0000-0006-000000000006', 'Nike Mock', 'mock-brand-nike'),
  ('00000003-0000-0000-0006-000000000007', 'Adidas Mock', 'mock-brand-adidas'),
  ('00000003-0000-0000-0006-000000000008', 'Uniqlo Mock', 'mock-brand-uniqlo'),
  ('00000003-0000-0000-0006-000000000009', 'Philips Mock', 'mock-brand-philips'),
  ('00000003-0000-0000-0006-000000000010', 'Logitech Mock', 'mock-brand-logitech')
ON CONFLICT (id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 11. 420 PRODUCTS (with variants, images, and inventory rows)
-- 420 products distributed evenly across 10 shops, 10 categories, 10 brands
-- -----------------------------------------------------------------------------
WITH product_generator AS (
  SELECT n,
         ('00000003-0000-0000-0007-' || lpad(n::text, 12, '0'))::uuid AS p_id,
         ('00000003-0000-0000-0004-' || lpad((((n - 1) % 10) + 1)::text, 12, '0'))::uuid AS s_id,
         ('00000003-0000-0000-0005-' || lpad((((n - 1) % 10) + 1)::text, 12, '0'))::uuid AS c_id,
         ('00000003-0000-0000-0006-' || lpad((((n - 1) % 10) + 1)::text, 12, '0'))::uuid AS b_id,
         ('00000003-0000-0000-0009-' || lpad(n::text, 12, '0'))::uuid AS v_id,
         ('00000003-0000-0000-0010-' || lpad(n::text, 12, '0'))::uuid AS img_id,
         ('00000003-0000-0000-0011-' || lpad(n::text, 12, '0'))::uuid AS inv_id,
         'Sản phẩm Cao Cấp ' ||
         (ARRAY['Titanium Pro','Max Speed','Ultra Smart','Elegance Line','Classic Fit','Eco Friendly','Flex Sport','Studio Sound','Home Master','Elite Tech'])[((n - 1) % 10) + 1] ||
         ' Model ' || lpad(n::text, 4, '0') AS p_name,
         'mock-sp-' || lpad(n::text, 4, '0') AS p_slug,
         'Mô tả chi tiết sản phẩm mã ' || n || ': Thiết kế hiện đại, chất lượng đạt tiêu chuẩn quốc tế, bảo hành chính hãng 12 tháng.' AS p_desc,
         CASE WHEN n % 35 = 0 THEN 'draft' WHEN n % 50 = 0 THEN 'pending' ELSE 'approved' END AS p_status,
         CASE WHEN n % 35 = 0 OR n % 50 = 0 THEN NULL ELSE NOW() - make_interval(days => (n % 90)) END AS p_pub_at,
         (120000 + (n % 70) * 45000)::numeric(18,2) AS v_price,
         'MOCK-SKU-' || lpad(n::text, 4, '0') AS v_sku,
         json_build_object(
           'color', (ARRAY['Đen Nhám','Trắng Ngọc Trai','Xanh Navy','Xám Không Gian','Vàng Champagne'])[((n - 1) % 5) + 1],
           'edition', 'Phiên bản V' || (((n - 1) % 3) + 1)
         ) AS v_attr,
         30 + (n % 120) AS inv_on_hand,
         (n % 4) AS inv_reserved
  FROM generate_series(1, 420) AS s(n)
),
inserted_products AS (
  INSERT INTO products (id, shop_id, category_id, brand_id, name, slug, description, status, published_at, created_at, updated_at)
  SELECT p_id, s_id, c_id, b_id, p_name, p_slug, p_desc, p_status, p_pub_at,
         NOW() - make_interval(days => (n % 100)),
         NOW() - make_interval(days => (n % 100))
  FROM product_generator
  ON CONFLICT (id) DO NOTHING
  RETURNING id
),
inserted_variants AS (
  INSERT INTO product_variants (id, product_id, sku, price, attributes, is_active)
  SELECT pg.v_id, pg.p_id, pg.v_sku, pg.v_price, pg.v_attr, TRUE
  FROM product_generator pg
  JOIN inserted_products ip ON ip.id = pg.p_id
  ON CONFLICT (id) DO NOTHING
  RETURNING id, product_id
),
inserted_images AS (
  INSERT INTO product_images (id, product_id, variant_id, url, sort_order)
  SELECT pg.img_id, pg.p_id, pg.v_id,
         CASE ((pg.n - 1) % 10) + 1
           WHEN 1 THEN 'https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?auto=format&fit=crop&w=800&q=80'
           WHEN 2 THEN 'https://images.unsplash.com/photo-1496181133206-80ce9b88a853?auto=format&fit=crop&w=800&q=80'
           WHEN 3 THEN 'https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=800&q=80'
           WHEN 4 THEN 'https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?auto=format&fit=crop&w=800&q=80'
           WHEN 5 THEN 'https://images.unsplash.com/photo-1483985988355-763728e1935b?auto=format&fit=crop&w=800&q=80'
           WHEN 6 THEN 'https://images.unsplash.com/photo-1556911220-e15b29be8c8f?auto=format&fit=crop&w=800&q=80'
           WHEN 7 THEN 'https://images.unsplash.com/photo-1600210492486-724fe5c67fb0?auto=format&fit=crop&w=800&q=80'
           WHEN 8 THEN 'https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=800&q=80'
           WHEN 9 THEN 'https://images.unsplash.com/photo-1612817288484-6f916006741a?auto=format&fit=crop&w=800&q=80'
           ELSE 'https://images.unsplash.com/photo-1544947950-fa07a98d237f?auto=format&fit=crop&w=800&q=80'
         END,
         0
  FROM product_generator pg
  JOIN (
    SELECT id FROM inserted_variants
    UNION
    SELECT v.id
    FROM product_variants v
    JOIN product_generator existing_seed ON existing_seed.v_id = v.id
  ) iv ON iv.id = pg.v_id
  ON CONFLICT (id) DO UPDATE SET url = EXCLUDED.url
  WHERE product_images.product_id = EXCLUDED.product_id
    AND product_images.variant_id = EXCLUDED.variant_id
  RETURNING id
)
INSERT INTO inventories (id, variant_id, quantity_on_hand, quantity_reserved, created_at, updated_at)
SELECT pg.inv_id, pg.v_id, pg.inv_on_hand, pg.inv_reserved,
       NOW() - INTERVAL '30 days',
       NOW() - INTERVAL '30 days'
FROM product_generator pg
JOIN inserted_variants iv ON iv.id = pg.v_id
ON CONFLICT (variant_id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 12. INVENTORY MOVEMENTS
-- 50 initial warehouse import logs
-- -----------------------------------------------------------------------------
INSERT INTO inventory_movements (id, variant_id, quantity_delta, movement_type, reference_id, created_at)
SELECT ('00000003-0000-0000-0019-' || lpad(n::text, 12, '0'))::uuid,
       ('00000003-0000-0000-0009-' || lpad(n::text, 12, '0'))::uuid,
       30 + (n % 120),
       'IMPORT',
       NULL,
       NOW() - INTERVAL '30 days'
FROM generate_series(1, 50) AS s(n)
ON CONFLICT (id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 13. PRODUCT MODERATIONS
-- 50 product moderation history rows
-- -----------------------------------------------------------------------------
INSERT INTO product_moderations (id, product_id, moderator_id, decision, reason, created_at)
SELECT ('00000003-0000-0000-0017-' || lpad(n::text, 12, '0'))::uuid,
       ('00000003-0000-0000-0007-' || lpad(n::text, 12, '0'))::uuid,
       ('00000003-0000-0000-0001-000000000002')::uuid,
       CASE WHEN n % 50 = 0 THEN 'rejected' ELSE 'approved' END,
       CASE WHEN n % 50 = 0 THEN 'Ảnh bìa chưa đạt chuẩn phân giải 800x800' ELSE 'Sản phẩm đầy đủ thông tin hợp lệ và kiểm duyệt thành công' END,
       NOW() - make_interval(days => (n % 40))
FROM generate_series(1, 50) AS s(n)
ON CONFLICT (id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 14. WISHLISTS
-- 60 customer wishlists
-- -----------------------------------------------------------------------------
INSERT INTO wishlists (user_id, product_id, created_at)
SELECT ('00000003-0000-0000-0001-' || lpad((19 + ((n - 1) % 32))::text, 12, '0'))::uuid,
       ('00000003-0000-0000-0007-' || lpad((((n * 7) % 420) + 1)::text, 12, '0'))::uuid,
       NOW() - make_interval(days => (20 - (n % 18)))
FROM generate_series(1, 60) AS s(n)
ON CONFLICT (user_id, product_id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 15. CARTS & CART ITEMS
-- Carts for customers 19 to 50, with 50 items
-- -----------------------------------------------------------------------------
INSERT INTO carts (id, user_id, created_at, updated_at)
SELECT ('00000003-0000-0000-0012-' || lpad(n::text, 12, '0'))::uuid,
       ('00000003-0000-0000-0001-' || lpad((18 + n)::text, 12, '0'))::uuid,
       NOW() - INTERVAL '15 days',
       NOW() - INTERVAL '15 days'
FROM generate_series(1, 32) AS s(n)
ON CONFLICT (user_id) DO NOTHING;

INSERT INTO cart_items (id, cart_id, variant_id, quantity)
SELECT ('00000003-0000-0000-0013-' || lpad(n::text, 12, '0'))::uuid,
       ('00000003-0000-0000-0012-' || lpad((((n - 1) % 32) + 1)::text, 12, '0'))::uuid,
       ('00000003-0000-0000-0009-' || lpad((((n * 5) % 420) + 1)::text, 12, '0'))::uuid,
       ((n % 3) + 1)
FROM generate_series(1, 50) AS s(n)
ON CONFLICT (cart_id, variant_id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 16. ORDERS, SHOP ORDERS, ORDER ITEMS, ORDER STATUS HISTORIES
-- 30 realistic orders with safety tokens (idempotency_key, checkout_request_hash, shipping_amount, shipping_policy)
-- -----------------------------------------------------------------------------
WITH order_data AS (
  SELECT n,
         ('00000003-0000-0000-0020-' || lpad(n::text, 12, '0'))::uuid AS o_id,
         ('00000003-0000-0000-0021-' || lpad(n::text, 12, '0'))::uuid AS so_id,
         ('00000003-0000-0000-0022-' || lpad(n::text, 12, '0'))::uuid AS oi_id,
         'MOCK-ORD-' || to_char(NOW(), 'YYYYMM') || '-' || lpad(n::text, 5, '0') AS o_num,
         ('00000003-0000-0000-0001-' || lpad((19 + ((n - 1) % 32))::text, 12, '0'))::uuid AS u_id,
         ('00000003-0000-0000-0004-' || lpad((((n - 1) % 10) + 1)::text, 12, '0'))::uuid AS s_id,
         ('00000003-0000-0000-0007-' || lpad((((n * 11) % 420) + 1)::text, 12, '0'))::uuid AS p_id,
         ('00000003-0000-0000-0009-' || lpad((((n * 11) % 420) + 1)::text, 12, '0'))::uuid AS v_id,
         (ARRAY['COMPLETED','DELIVERED','PROCESSING','CONFIRMED','PENDING'])[((n - 1) % 5) + 1] AS o_status,
         (350000 + (n % 10) * 125000)::numeric(18,2) AS total_amt,
         json_build_object(
           'recipient_name', 'Khách hàng ' || (((n - 1) % 32) + 1),
           'recipient_phone', '0981' || lpad((19 + ((n - 1) % 32))::text, 6, '0'),
           'province', 'TP. Hồ Chí Minh',
           'district', 'Quận 1',
           'ward', 'Phường Bến Nghé',
           'address_line', 'Số ' || (n * 12) || ' Đường Lê Lợi'
         ) AS addr_snap,
         ('00000003-0000-0000-0099-' || lpad(n::text, 12, '0'))::uuid AS idem_key,
         md5('mock_checkout_hash_' || n::text) AS req_hash,
         NOW() - make_interval(days => (35 - n)) AS created_time
  FROM generate_series(1, 30) AS s(n)
),
inserted_orders AS (
  INSERT INTO orders (id, order_number, user_id, status, total_amount, shipping_address_snapshot, idempotency_key, checkout_request_hash, shipping_amount, shipping_policy, created_at, updated_at)
  SELECT o_id, o_num, u_id, o_status, total_amt, addr_snap, idem_key, req_hash, 0.00, 'FREE_SHIPPING', created_time, created_time
  FROM order_data
  ON CONFLICT (id) DO NOTHING
  RETURNING id
),
inserted_shop_orders AS (
  INSERT INTO shop_orders (id, order_id, shop_id, status, subtotal_amount, created_at, updated_at)
  SELECT od.so_id, od.o_id, od.s_id, od.o_status, od.total_amt, od.created_time, od.created_time
  FROM order_data od
  JOIN inserted_orders io ON io.id = od.o_id
  ON CONFLICT (id) DO NOTHING
  RETURNING id, order_id
),
inserted_order_items AS (
  INSERT INTO order_items (id, shop_order_id, product_id, variant_id, product_name, sku_snapshot, attributes_snapshot, unit_price, quantity, total_amount)
  SELECT od.oi_id, od.so_id, od.p_id, od.v_id,
         'Sản phẩm mã ' || (((od.n * 11) % 420) + 1),
         'MOCK-SKU-' || lpad((((od.n * 11) % 420) + 1)::text, 4, '0'),
         json_build_object('color', 'Đen Nhám', 'edition', 'Phiên bản V1'),
         od.total_amt,
         1,
         od.total_amt
  FROM order_data od
  JOIN inserted_shop_orders iso ON iso.id = od.so_id
  ON CONFLICT (id) DO NOTHING
  RETURNING id
)
INSERT INTO order_status_histories (id, shop_order_id, changed_by, old_status, new_status, changed_at)
SELECT ('00000003-0000-0000-0023-' || lpad(od.n::text, 12, '0'))::uuid,
       od.so_id,
       ('00000003-0000-0000-0001-000000000002')::uuid,
       'PENDING',
       od.o_status,
       od.created_time + INTERVAL '2 hours'
FROM order_data od
JOIN inserted_shop_orders iso ON iso.id = od.so_id
ON CONFLICT (id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 17. PAYMENTS
-- 30 payments corresponding to the 30 orders
-- -----------------------------------------------------------------------------
INSERT INTO payments (id, order_id, method, amount, status, created_at, updated_at)
SELECT ('00000003-0000-0000-0024-' || lpad(n::text, 12, '0'))::uuid,
       ('00000003-0000-0000-0020-' || lpad(n::text, 12, '0'))::uuid,
       (ARRAY['COD', 'VNPAY', 'MOMO', 'BANK_TRANSFER'])[((n - 1) % 4) + 1],
       o.total_amount,
       CASE WHEN n % 5 = 0 THEN 'PENDING' ELSE 'COMPLETED' END,
       o.created_at,
       o.created_at
FROM generate_series(1, 30) AS s(n)
JOIN orders o ON o.id = ('00000003-0000-0000-0020-' || lpad(n::text, 12, '0'))::uuid
ON CONFLICT (id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 18. SHIPMENTS
-- 30 shipments corresponding to the 30 shop orders
-- -----------------------------------------------------------------------------
INSERT INTO shipments (id, shop_order_id, tracking_number, carrier, status, created_at, updated_at)
SELECT ('00000003-0000-0000-0025-' || lpad(n::text, 12, '0'))::uuid,
       ('00000003-0000-0000-0021-' || lpad(n::text, 12, '0'))::uuid,
       'VNPOST' || lpad((1000000 + n)::text, 10, '0'),
       (ARRAY['GiaoHangNhanh', 'ViettelPost', 'ShopeeExpress', 'VNPost'])[((n - 1) % 4) + 1],
       CASE WHEN n % 5 = 0 THEN 'PREPARING' ELSE 'DELIVERED' END,
       so.created_at + INTERVAL '4 hours',
       so.created_at + INTERVAL '4 hours'
FROM generate_series(1, 30) AS s(n)
JOIN shop_orders so ON so.id = ('00000003-0000-0000-0021-' || lpad(n::text, 12, '0'))::uuid
ON CONFLICT (id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 19. PRODUCT REVIEWS
-- 30 authentic reviews tied directly to the order items
-- -----------------------------------------------------------------------------
INSERT INTO product_reviews (id, user_id, product_id, order_item_id, rating, comment, status, created_at, updated_at)
SELECT ('00000003-0000-0000-0026-' || lpad(n::text, 12, '0'))::uuid,
       o.user_id,
       oi.product_id,
       oi.id,
       ((n % 2) + 4),
       (ARRAY[
         'Sản phẩm sử dụng rất tốt, chất lượng hoàn thiện cao, đóng gói kỹ càng!',
         'Giao hàng nhanh hơn dự kiến, đóng gói cẩn thận 2 lớp, sản phẩm đúng mẫu.',
         'Rất hài lòng về chất lượng sản phẩm cũng như dịch vụ tư vấn của shop.',
         'Sản phẩm đẹp xuất sắc trong tầm giá, dùng rất êm và bền bỉ.',
         'Đã nhận được hàng đúng như mô tả, cho shop 5 sao chất lượng phục vụ!'
       ])[((n - 1) % 5) + 1],
       'approved',
       so.created_at + INTERVAL '2 days',
       so.created_at + INTERVAL '2 days'
FROM generate_series(1, 30) AS s(n)
JOIN order_items oi ON oi.id = ('00000003-0000-0000-0022-' || lpad(n::text, 12, '0'))::uuid
JOIN shop_orders so ON so.id = oi.shop_order_id
JOIN orders o ON o.id = so.order_id
ON CONFLICT (order_item_id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 20. AUDIT LOGS
-- 40 system audit logs
-- -----------------------------------------------------------------------------
INSERT INTO audit_logs (id, actor_id, action, entity_type, entity_id, detail, created_at)
SELECT ('00000003-0000-0000-0027-' || lpad(n::text, 12, '0'))::uuid,
       ('00000003-0000-0000-0001-000000000002')::uuid,
       (ARRAY['USER_LOGIN', 'ORDER_CREATED', 'PRODUCT_APPROVED', 'SELLER_APPROVED', 'SETTINGS_UPDATED'])[((n - 1) % 5) + 1],
       (ARRAY['user', 'order', 'product', 'seller_application', 'system'])[((n - 1) % 5) + 1],
       ('00000003-0000-0000-0001-' || lpad(n::text, 12, '0'))::uuid,
       json_build_object(
         'event', 'Audit event execution #' || n,
         'status', 'SUCCESS',
         'ip_address', '192.168.1.' || (10 + (n % 50))
       ),
       NOW() - make_interval(days => (40 - n))
FROM generate_series(1, 40) AS s(n)
ON CONFLICT (id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 21. SHOP CONVERSATIONS & MESSAGES
-- 20 customer-shop conversations, each with 2 messages (inquiry and seller response)
-- -----------------------------------------------------------------------------
INSERT INTO shop_conversations (id, shop_id, customer_id, created_at, updated_at)
SELECT ('00000003-0000-0000-0028-' || lpad(n::text, 12, '0'))::uuid,
       ('00000003-0000-0000-0004-' || lpad((((n - 1) % 10) + 1)::text, 12, '0'))::uuid,
       ('00000003-0000-0000-0001-' || lpad((19 + (n - 1))::text, 12, '0'))::uuid,
       NOW() - make_interval(days => (25 - n)),
       NOW() - make_interval(days => (25 - n))
FROM generate_series(1, 20) AS s(n)
ON CONFLICT (shop_id, customer_id) DO NOTHING;

INSERT INTO shop_messages (id, conversation_id, sender_id, body, created_at)
-- Message 1: Customer asks question
SELECT ('00000003-0000-0000-0029-' || lpad((n * 2 - 1)::text, 12, '0'))::uuid,
       sc.id,
       sc.customer_id,
       'Dạ shop cho mình hỏi sản phẩm này còn màu đen và có hỗ trợ giao hỏa tốc không ạ?',
       sc.created_at
FROM generate_series(1, 20) AS s(n)
JOIN shop_conversations sc ON sc.id = ('00000003-0000-0000-0028-' || lpad(n::text, 12, '0'))::uuid
UNION ALL
-- Message 2: Shop owner responds
SELECT ('00000003-0000-0000-0029-' || lpad((n * 2)::text, 12, '0'))::uuid,
       sc.id,
       sh.owner_id,
       'Dạ shop chào bạn! Mẫu này bên shop luôn sẵn hàng và có hỗ trợ giao hỏa tốc trong 2 giờ bạn nhé.',
       sc.created_at + INTERVAL '15 minutes'
FROM generate_series(1, 20) AS s(n)
JOIN shop_conversations sc ON sc.id = ('00000003-0000-0000-0028-' || lpad(n::text, 12, '0'))::uuid
JOIN shops sh ON sh.id = sc.shop_id
ON CONFLICT (id) DO NOTHING;

COMMIT;

