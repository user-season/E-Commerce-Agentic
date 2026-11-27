-- Repeatable PostgreSQL demo seed for the schema in 01-init.sql.
-- PostgreSQL executes this automatically only for a fresh data directory.
-- For an existing DB, apply migrations first, then run this file manually.
-- Demo password for every sample account: Password123!
-- The Argon2id hash below is carried forward from the previous demo seed.
-- Creates 20 users, 8 shops, 5 categories, 5 brands, and exactly 400 products,
-- each with one product variant, inventory row, and image.

BEGIN;

INSERT INTO roles (id, code, name) VALUES
 ('00000000-0000-0000-0002-000000000001', 'SUPER_ADMIN', 'Quản trị viên cấp cao'),
 ('00000000-0000-0000-0002-000000000002', 'ADMIN', 'Quản trị viên'),
 ('00000000-0000-0000-0002-000000000003', 'SELLER', 'Chủ gian hàng'),
 ('00000000-0000-0000-0002-000000000004', 'STAFF', 'Nhân viên'),
 ('00000000-0000-0000-0002-000000000005', 'CUSTOMER', 'Khách hàng')
ON CONFLICT (code) DO NOTHING;

INSERT INTO permissions (id, code, description) VALUES
 ('00000000-0000-0000-0003-000000000001', 'user:read', 'Xem người dùng'),
 ('00000000-0000-0000-0003-000000000002', 'shop:read', 'Xem cửa hàng'),
 ('00000000-0000-0000-0003-000000000003', 'product:read', 'Xem sản phẩm'),
 ('00000000-0000-0000-0003-000000000004', 'order:write', 'Tạo đơn hàng')
ON CONFLICT (code) DO NOTHING;

INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id
FROM (VALUES
 ('SUPER_ADMIN','user:read'), ('SUPER_ADMIN','shop:read'), ('SUPER_ADMIN','product:read'), ('SUPER_ADMIN','order:write'),
 ('ADMIN','user:read'), ('ADMIN','shop:read'),
 ('SELLER','shop:read'), ('SELLER','product:read'),
 ('STAFF','shop:read'), ('STAFF','product:read'),
 ('CUSTOMER','product:read'), ('CUSTOMER','order:write')
) AS x(role_code, permission_code)
JOIN roles r ON r.code=x.role_code
JOIN permissions p ON p.code=x.permission_code
ON CONFLICT (role_id, permission_id) DO NOTHING;

-- 20 fixed accounts: admin, superadmin, 8 shop owners, 2 staff, 8 customers.
WITH users_seed AS (
 SELECT n,
        ('00000000-0000-0000-0001-' || lpad(n::text,12,'0'))::uuid AS id,
       --  Password123!
        CASE WHEN n=1 THEN 'admin@naoh.com'
             WHEN n=2 THEN 'superadmin@naoh.com'
             WHEN n BETWEEN 3 AND 10 THEN 'seller' || (n-2) || '@naoh.com'
             WHEN n BETWEEN 11 AND 12 THEN 'staff' || (n-10) || '@naoh.com'
             ELSE 'customer' || (n-12) || '@naoh.com' END AS email,
        CASE WHEN n<=2 THEN '090100' || lpad(n::text,4,'0')
             WHEN n<=10 THEN '090200' || lpad((n-2)::text,4,'0')
             WHEN n<=12 THEN '090300' || lpad((n-10)::text,4,'0')
             ELSE '090400' || lpad((n-12)::text,4,'0') END AS phone,
        CASE WHEN n=1 THEN 'Quản trị viên NAOH'
             WHEN n=2 THEN 'Quản trị cấp cao NAOH'
             WHEN n BETWEEN 3 AND 10 THEN 'Chủ shop mẫu ' || (n-2)
             WHEN n BETWEEN 11 AND 12 THEN 'Nhân viên mẫu ' || (n-10)
             ELSE 'Khách hàng mẫu ' || (n-12) END AS full_name
 FROM generate_series(1,20) AS s(n)
)
INSERT INTO users (id,email,phone,password_hash,full_name,status)
SELECT id,email,phone,
 '$argon2id$v=19$m=65536,t=3,p=4$wij5/HQQzPArA1RgaQogcg$dazDD7SwhqHyNXiV7xPJrQF7kAs6Wxl9vVMsst/NhdI',
 full_name,'active'
FROM users_seed
ON CONFLICT (id) DO NOTHING;

-- Assign a single main role to each of the 20 deterministic demo users.
INSERT INTO user_roles (user_id,role_id)
SELECT ('00000000-0000-0000-0001-' || lpad(n::text,12,'0'))::uuid,
       CASE WHEN n=1 THEN '00000000-0000-0000-0002-000000000002'::uuid
            WHEN n=2 THEN '00000000-0000-0000-0002-000000000001'::uuid
            WHEN n BETWEEN 3 AND 10 THEN '00000000-0000-0000-0002-000000000003'::uuid
            WHEN n BETWEEN 11 AND 12 THEN '00000000-0000-0000-0002-000000000004'::uuid
            ELSE '00000000-0000-0000-0002-000000000005'::uuid END
FROM generate_series(1,20) AS s(n)
ON CONFLICT (user_id,role_id) DO NOTHING;

-- Addresses for 8 demo customers.
INSERT INTO user_addresses (id,user_id,recipient_name,recipient_phone,province,district,ward,address_line,is_default)
SELECT ('00000000-0000-0000-0008-' || lpad(n::text,12,'0'))::uuid,
       ('00000000-0000-0000-0001-' || lpad((n+12)::text,12,'0'))::uuid,
       'Khách hàng mẫu ' || n, '090400' || lpad(n::text,4,'0'),
       'TP. Hồ Chí Minh','Quận 1','Phường Bến Nghé','Địa chỉ mẫu ' || n,TRUE
FROM generate_series(1,8) AS s(n)
ON CONFLICT (id) DO NOTHING;

-- Eight shops owned by the eight seller accounts (users 3-10).
INSERT INTO shops (id,owner_id,name,slug,description,status,is_on_vacation)
SELECT ('00000000-0000-0000-0004-' || lpad(n::text,12,'0'))::uuid,
       ('00000000-0000-0000-0001-' || lpad((n+2)::text,12,'0'))::uuid,
       'NAOH Demo Shop ' || n,'naoh-demo-shop-' || n,
       'Gian hàng mẫu số ' || n,'active',FALSE
FROM generate_series(1,8) AS s(n)
ON CONFLICT (id) DO NOTHING;

INSERT INTO shop_members (id,shop_id,user_id,role,status)
SELECT ('00000000-0000-0000-0014-' || lpad(n::text,12,'0'))::uuid,
       ('00000000-0000-0000-0004-' || lpad(n::text,12,'0'))::uuid,
       ('00000000-0000-0000-0001-' || lpad((10+n)::text,12,'0'))::uuid,
       'STAFF','active'
FROM generate_series(1,2) AS s(n)
ON CONFLICT (shop_id,user_id) DO NOTHING;

-- Small category/brand catalogs referenced by all generated products.
INSERT INTO categories (id,parent_id,name,slug,is_active) VALUES
 ('00000000-0000-0000-0005-000000000101',NULL,'Điện thoại','dien-thoai-demo',TRUE),
 ('00000000-0000-0000-0005-000000000102',NULL,'Máy tính','may-tinh-demo',TRUE),
 ('00000000-0000-0000-0005-000000000103',NULL,'Đồ gia dụng','do-gia-dung-demo',TRUE),
 ('00000000-0000-0000-0005-000000000104',NULL,'Thời trang','thoi-trang-demo',TRUE),
 ('00000000-0000-0000-0005-000000000105',NULL,'Thể thao','the-thao-demo',TRUE)
ON CONFLICT (id) DO NOTHING;

INSERT INTO brands (id,name,slug) VALUES
 ('00000000-0000-0000-0006-000000000001','NAOH Demo','naoh-demo'),
 ('00000000-0000-0000-0006-000000000002','Tech Sample','tech-sample'),
 ('00000000-0000-0000-0006-000000000003','Home Sample','home-sample'),
 ('00000000-0000-0000-0006-000000000004','Style Sample','style-sample'),
 ('00000000-0000-0000-0006-000000000005','Sport Sample','sport-sample')
ON CONFLICT (id) DO NOTHING;

-- 400 products; each row's generated IDs are stable, and one variant, image and
-- inventory row are inserted for every product. Generated values cycle through
-- the seeded shops, categories and brands to give varied catalog results.
WITH product_seed AS (
 SELECT n,
        ('00000000-0000-0000-0007-' || lpad(n::text,12,'0'))::uuid AS product_id,
        ('00000000-0000-0000-0009-' || lpad(n::text,12,'0'))::uuid AS variant_id,
        ('00000000-0000-0000-0010-' || lpad(n::text,12,'0'))::uuid AS image_id,
        ('00000000-0000-0000-0011-' || lpad(n::text,12,'0'))::uuid AS inventory_id
 FROM generate_series(1,400) AS s(n)
), inserted_products AS (
 INSERT INTO products (id,shop_id,category_id,brand_id,name,slug,description,status,published_at)
 SELECT product_id,
        ('00000000-0000-0000-0004-' || lpad((((n-1)%8)+1)::text,12,'0'))::uuid,
        ('00000000-0000-0000-0005-' || lpad((100+((n-1)%5)+1)::text,12,'0'))::uuid,
        ('00000000-0000-0000-0006-' || lpad((((n-1)%5)+1)::text,12,'0'))::uuid,
        'Sản phẩm demo NAOH ' || lpad(n::text,3,'0'),
        'san-pham-demo-naoh-' || lpad(n::text,3,'0'),
        'Mô tả sản phẩm mẫu ' || n || ', dùng kiểm thử danh mục, tìm kiếm và phân trang.',
        'approved', NOW() - make_interval(days => n%90)
 FROM product_seed
 ON CONFLICT (id) DO NOTHING
 RETURNING id
), inserted_variants AS (
 INSERT INTO product_variants (id,product_id,sku,price,attributes,is_active)
 SELECT p.variant_id,p.product_id,'NAOH-DEMO-' || lpad(p.n::text,3,'0'),
        (100000 + (p.n%50)*25000)::numeric(18,2),
        json_build_object('color',CASE WHEN p.n%2=0 THEN 'Đen' ELSE 'Trắng' END,
                          'model','Mẫu ' || lpad(p.n::text,3,'0')),
        TRUE
 FROM product_seed p JOIN inserted_products i ON i.id=p.product_id
 ON CONFLICT (id) DO NOTHING
 RETURNING id,product_id
), inserted_images AS (
 INSERT INTO product_images (id,product_id,variant_id,url,sort_order)
 SELECT p.image_id,p.product_id,p.variant_id,
        CASE ((p.n - 1) % 5) + 1
	          WHEN 1 THEN 'https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?auto=format&fit=crop&w=800&q=80'
	          WHEN 2 THEN 'https://images.unsplash.com/photo-1496181133206-80ce9b88a853?auto=format&fit=crop&w=800&q=80'
	          WHEN 3 THEN 'https://images.unsplash.com/photo-1556911220-e15b29be8c8f?auto=format&fit=crop&w=800&q=80'
	          WHEN 4 THEN 'https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?auto=format&fit=crop&w=800&q=80'
	          ELSE 'https://images.unsplash.com/photo-1461896836934-ffe607ba8211?auto=format&fit=crop&w=800&q=80'
	        END,0
 FROM product_seed p
 JOIN (
     SELECT id FROM inserted_variants
     UNION
     SELECT v.id
     FROM product_variants v
     JOIN product_seed existing_seed ON existing_seed.variant_id = v.id
 ) v ON v.id = p.variant_id
 ON CONFLICT (id) DO UPDATE SET url=EXCLUDED.url
 WHERE product_images.product_id=EXCLUDED.product_id
   AND product_images.variant_id=EXCLUDED.variant_id
 RETURNING id
)
INSERT INTO inventories (id,variant_id,quantity_on_hand,quantity_reserved)
SELECT p.inventory_id,p.variant_id,10+(p.n%91),0
FROM product_seed p JOIN inserted_variants v ON v.id=p.variant_id
ON CONFLICT (variant_id) DO NOTHING;

-- Demo cart for customer 1; its item references a real seeded variant.
INSERT INTO carts (id,user_id)
VALUES ('00000000-0000-0000-0012-000000000001','00000000-0000-0000-0001-000000000013')
ON CONFLICT (user_id) DO NOTHING;
INSERT INTO cart_items (id,cart_id,variant_id,quantity)
VALUES ('00000000-0000-0000-0013-000000000001',
        '00000000-0000-0000-0012-000000000001',
        '00000000-0000-0000-0009-000000000001',1)
ON CONFLICT (cart_id,variant_id) DO NOTHING;

COMMIT;
