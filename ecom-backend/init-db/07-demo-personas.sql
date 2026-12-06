-- Synthetic local demo only. Apply explicitly with psql -v ON_ERROR_STOP=1.
-- Supply customer_password_hash and seller_password_hash as psql variables.
-- Requires Alembic 0011 and existing 03/05/06 datasets; never replay old seeds.
-- Additive/idempotent: no deletes, no inventory replay, no reset of progressed orders.
\set ON_ERROR_STOP on
\if :{?customer_password_hash}
\else
  \echo 'Missing customer_password_hash'
  \quit 1
\endif
\if :{?seller_password_hash}
\else
  \echo 'Missing seller_password_hash'
  \quit 1
\endif
BEGIN;
CREATE TEMP TABLE demo_credentials (customer_hash text, seller_hash text) ON COMMIT DROP;
INSERT INTO demo_credentials VALUES (:'customer_password_hash', :'seller_password_hash');
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM alembic_version WHERE version_num='0011') THEN
    RAISE EXCEPTION 'Expected schema 0011; review seed for newer migrations'; END IF;
  IF NOT EXISTS (SELECT 1 FROM users u JOIN shops s ON s.owner_id=u.id
      WHERE u.id='00000003-0000-0000-0001-000000000004'
        AND u.email='mock.seller1@naoh.com' AND u.status='active'
        AND s.id='00000003-0000-0000-0004-000000000001'
        AND s.status='active' AND NOT s.is_on_vacation) THEN
    RAISE EXCEPTION 'Synthetic TechZone seller/shop prerequisite missing'; END IF;
  IF EXISTS (SELECT 1 FROM users WHERE email='customer.demo@example.com'
      AND id<>'00000007-0000-0000-0001-000000000001')
    OR EXISTS (SELECT 1 FROM users WHERE id='00000007-0000-0000-0001-000000000001'
      AND email<>'customer.demo@example.com') THEN
    RAISE EXCEPTION 'Demo user identity collision; refusing overwrite'; END IF;
  IF NOT EXISTS (SELECT 1 FROM roles WHERE code='CUSTOMER')
    OR NOT EXISTS (SELECT 1 FROM user_roles ur JOIN roles r ON r.id=ur.role_id
      WHERE ur.user_id='00000003-0000-0000-0001-000000000004' AND r.code='SELLER') THEN
    RAISE EXCEPTION 'Demo roles missing'; END IF;
  IF EXISTS (SELECT 1 FROM demo_credentials WHERE customer_hash NOT LIKE '$argon2id$%'
      OR seller_hash NOT LIKE '$argon2id$%') THEN RAISE EXCEPTION 'Argon2id hashes required'; END IF;
END $$;
INSERT INTO users (id,email,password_hash,full_name,phone,status,email_verified_at)
SELECT '00000007-0000-0000-0001-000000000001','customer.demo@example.com',customer_hash,
  'Khách hàng Demo - Minh Anh','0900000001','active',now()
FROM demo_credentials ON CONFLICT (id) DO NOTHING;
-- Only the selected synthetic accounts have credentials rotated explicitly.
UPDATE users SET password_hash=c.customer_hash FROM demo_credentials c
WHERE id='00000007-0000-0000-0001-000000000001' AND email='customer.demo@example.com';
UPDATE users SET password_hash=c.seller_hash FROM demo_credentials c
WHERE id='00000003-0000-0000-0001-000000000004' AND email='mock.seller1@naoh.com';
UPDATE refresh_sessions SET revoked_at=now(),updated_at=now()
WHERE user_id IN ('00000007-0000-0000-0001-000000000001','00000003-0000-0000-0001-000000000004')
  AND revoked_at IS NULL;
INSERT INTO user_roles (user_id,role_id)
SELECT '00000007-0000-0000-0001-000000000001',id FROM roles WHERE code='CUSTOMER'
ON CONFLICT DO NOTHING;
INSERT INTO user_addresses (id,user_id,recipient_name,recipient_phone,province,district,ward,address_line,is_default)
VALUES ('00000007-0000-0000-0002-000000000001','00000007-0000-0000-0001-000000000001',
  'Minh Anh (khách demo)','0900000001','TP. Hồ Chí Minh','Gò Vấp','Phường 4',
  '12 Đường Demo - địa chỉ giả lập, không giao hàng thật',true) ON CONFLICT (id) DO NOTHING;

-- Preserve five source baskets and timestamps, replacing only identity/address.
-- Synthetic historical sales must not reserve/deduct stock a second time.
CREATE TEMP TABLE demo_history ON COMMIT DROP AS
SELECT id source_id,('00000007'||substr(md5('demo-order:'||id::text),9))::uuid target_id,
  row_number() OVER (ORDER BY created_at,id) n
FROM orders o WHERE user_id='00000005-0000-0000-0001-000000000001' AND status='COMPLETED'
  AND EXISTS (SELECT 1 FROM shop_orders so WHERE so.order_id=o.id)
  AND NOT EXISTS (SELECT 1 FROM shop_orders so WHERE so.order_id=o.id AND so.status<>'DELIVERED')
ORDER BY created_at,id LIMIT 5;
DO $$
BEGIN
  IF (SELECT count(*) FROM demo_history)<>5 THEN
    RAISE EXCEPTION 'Five fully delivered synthetic source baskets required'; END IF;
  IF EXISTS (SELECT 1 FROM demo_history h JOIN orders o ON o.id=h.source_id
      WHERE o.total_amount<>(SELECT sum(subtotal_amount) FROM shop_orders WHERE order_id=o.id))
    OR EXISTS (SELECT 1 FROM demo_history h JOIN shop_orders so ON so.order_id=h.source_id
      WHERE so.subtotal_amount<>(SELECT sum(total_amount) FROM order_items WHERE shop_order_id=so.id))
    OR EXISTS (SELECT 1 FROM demo_history h JOIN shop_orders so ON so.order_id=h.source_id
      JOIN order_items i ON i.shop_order_id=so.id WHERE i.total_amount<>i.unit_price*i.quantity)
  THEN RAISE EXCEPTION 'Source basket totals inconsistent'; END IF;
  IF EXISTS (SELECT 1 FROM demo_history h JOIN orders o ON o.id=h.target_id
      WHERE o.user_id<>'00000007-0000-0000-0001-000000000001') THEN
    RAISE EXCEPTION 'Target history UUID collision'; END IF;
END $$;
INSERT INTO orders (id,order_number,user_id,status,total_amount,shipping_address_snapshot,
  shipping_amount,shipping_policy,created_at,updated_at)
SELECT h.target_id,'DEMO-HISTORY-'||lpad(h.n::text,3,'0'),'00000007-0000-0000-0001-000000000001',
  o.status,o.total_amount,json_build_object('recipient_name',a.recipient_name,'recipient_phone',a.recipient_phone,
    'province',a.province,'district',a.district,'ward',a.ward,'address_line',a.address_line),
  o.shipping_amount,o.shipping_policy,o.created_at,o.updated_at
FROM demo_history h JOIN orders o ON o.id=h.source_id CROSS JOIN user_addresses a
WHERE a.id='00000007-0000-0000-0002-000000000001' ON CONFLICT (id) DO NOTHING;
INSERT INTO shop_orders (id,order_id,shop_id,status,subtotal_amount,created_at,updated_at)
SELECT ('00000007'||substr(md5('demo-part:'||so.id::text),9))::uuid,h.target_id,
  so.shop_id,so.status,so.subtotal_amount,so.created_at,so.updated_at
FROM demo_history h JOIN shop_orders so ON so.order_id=h.source_id ON CONFLICT (id) DO NOTHING;
INSERT INTO order_items (id,shop_order_id,product_id,variant_id,product_name,sku_snapshot,
  attributes_snapshot,unit_price,quantity,total_amount)
SELECT ('00000007'||substr(md5('demo-item:'||i.id::text),9))::uuid,
  ('00000007'||substr(md5('demo-part:'||so.id::text),9))::uuid,
  i.product_id,i.variant_id,i.product_name,i.sku_snapshot,i.attributes_snapshot,i.unit_price,i.quantity,i.total_amount
FROM demo_history h JOIN shop_orders so ON so.order_id=h.source_id
JOIN order_items i ON i.shop_order_id=so.id ON CONFLICT (id) DO NOTHING;
INSERT INTO payments (id,order_id,method,amount,status,created_at,updated_at)
SELECT ('00000007'||substr(md5('demo-payment:'||p.id::text),9))::uuid,h.target_id,
  p.method,p.amount,p.status,p.created_at,p.updated_at
FROM demo_history h JOIN payments p ON p.order_id=h.source_id ON CONFLICT (id) DO NOTHING;
INSERT INTO order_status_histories (id,shop_order_id,changed_by,old_status,new_status,changed_at)
SELECT ('00000007'||substr(md5('demo-event:'||so.id::text),9))::uuid,
  ('00000007'||substr(md5('demo-part:'||so.id::text),9))::uuid,
  '00000007-0000-0000-0001-000000000001','SHIPPED','DELIVERED',so.updated_at
FROM demo_history h JOIN shop_orders so ON so.order_id=h.source_id ON CONFLICT (id) DO NOTHING;
INSERT INTO wishlists (user_id,product_id)
SELECT '00000007-0000-0000-0001-000000000001',id FROM products
WHERE id IN ('00000006-0000-0000-0007-000000000056','00000006-0000-0000-0007-000000000058')
ON CONFLICT DO NOTHING;
INSERT INTO followed_shops (user_id,shop_id)
VALUES ('00000007-0000-0000-0001-000000000001','00000003-0000-0000-0004-000000000001') ON CONFLICT DO NOTHING;
INSERT INTO carts (id,user_id) VALUES
('00000007-0000-0000-0003-000000000001','00000007-0000-0000-0001-000000000001') ON CONFLICT DO NOTHING;
INSERT INTO cart_items (id,cart_id,variant_id,quantity)
SELECT '00000007-0000-0000-0003-000000000002',c.id,v.id,1
FROM carts c CROSS JOIN product_variants v JOIN inventories i ON i.variant_id=v.id
WHERE c.user_id='00000007-0000-0000-0001-000000000001'
  AND v.id='00000006-0000-0000-0009-000000000115' AND v.is_active
  AND i.quantity_on_hand>i.quantity_reserved ON CONFLICT DO NOTHING;
INSERT INTO shop_conversations (id,shop_id,customer_id) VALUES
('00000007-0000-0000-0004-000000000001','00000003-0000-0000-0004-000000000001',
 '00000007-0000-0000-0001-000000000001') ON CONFLICT DO NOTHING;
INSERT INTO shop_messages (id,conversation_id,sender_id,body,created_at)
SELECT '00000007-0000-0000-0004-000000000002',id,'00000007-0000-0000-0001-000000000001',
 'Chào shop, bàn phím Logitech không dây đa thiết bị có phù hợp làm việc văn phòng không?',now()-interval '2 hours'
FROM shop_conversations WHERE shop_id='00000003-0000-0000-0004-000000000001'
  AND customer_id='00000007-0000-0000-0001-000000000001' ON CONFLICT (id) DO NOTHING;
INSERT INTO shop_messages (id,conversation_id,sender_id,body,created_at)
SELECT '00000007-0000-0000-0004-000000000003',id,'00000003-0000-0000-0001-000000000004',
 'Chào bạn! Bạn có thể xem thông số, chọn biến thể còn hàng và đặt COD. Đây là hội thoại minh họa.',now()-interval '1 hour'
FROM shop_conversations WHERE shop_id='00000003-0000-0000-0004-000000000001'
  AND customer_id='00000007-0000-0000-0001-000000000001' ON CONFLICT (id) DO NOTHING;
INSERT INTO product_reviews (id,user_id,product_id,order_item_id,rating,comment,status)
SELECT '00000007-0000-0000-0005-000000000001','00000007-0000-0000-0001-000000000001',
 i.product_id,i.id,5,'Đánh giá giả lập cho demo: đúng biến thể, trải nghiệm đặt COD thuận tiện.','visible'
FROM order_items i JOIN shop_orders so ON so.id=i.shop_order_id JOIN orders o ON o.id=so.order_id
WHERE o.user_id='00000007-0000-0000-0001-000000000001' AND o.order_number LIKE 'DEMO-HISTORY-%'
  AND so.status='DELIVERED' AND so.shop_id='00000003-0000-0000-0004-000000000001'
ORDER BY o.order_number,i.id LIMIT 1 ON CONFLICT DO NOTHING;
INSERT INTO user_notifications (id,user_id,category,title,body,link_url) VALUES
('00000007-0000-0000-0006-000000000001','00000007-0000-0000-0001-000000000001','system',
 'Tài khoản demo đã sẵn sàng','Dữ liệu giả lập: địa chỉ, lịch sử mua hàng, wishlist và hội thoại TechZone.','/account/orders')
ON CONFLICT (id) DO NOTHING;
DO $$
BEGIN
  IF (SELECT count(*) FROM orders WHERE user_id='00000007-0000-0000-0001-000000000001'
      AND order_number LIKE 'DEMO-HISTORY-%')<>5 THEN RAISE EXCEPTION 'Demo history incomplete'; END IF;
  IF (SELECT count(*) FROM wishlists WHERE user_id='00000007-0000-0000-0001-000000000001')<2
    OR NOT EXISTS (SELECT 1 FROM user_addresses WHERE user_id='00000007-0000-0000-0001-000000000001' AND is_default)
    OR NOT EXISTS (SELECT 1 FROM product_reviews WHERE id='00000007-0000-0000-0005-000000000001')
    OR (SELECT count(*) FROM shop_messages WHERE id IN ('00000007-0000-0000-0004-000000000002','00000007-0000-0000-0004-000000000003'))<>2
  THEN RAISE EXCEPTION 'Demo profile/catalog prerequisites incomplete'; END IF;
  IF EXISTS (SELECT 1 FROM orders o JOIN shop_orders so ON so.order_id=o.id
      JOIN order_items i ON i.shop_order_id=so.id WHERE o.user_id='00000007-0000-0000-0001-000000000001'
        AND o.order_number LIKE 'DEMO-HISTORY-%' AND (so.status<>'DELIVERED' OR i.total_amount<>i.unit_price*i.quantity))
  THEN RAISE EXCEPTION 'Demo history invalid'; END IF;
END $$;
COMMIT;
SELECT 'demo_ready' result,
 (SELECT count(*) FROM orders WHERE user_id='00000007-0000-0000-0001-000000000001') customer_orders,
 (SELECT count(*) FROM products WHERE shop_id='00000003-0000-0000-0004-000000000001' AND status='approved') seller_products;
