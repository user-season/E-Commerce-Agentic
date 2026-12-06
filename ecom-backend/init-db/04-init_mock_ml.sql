-- =============================================================================
-- SYNTHETIC RECOMMENDER Recommendation DATASET SEED (PostgreSQL)
-- Implements specification: recommender-data-spec-59eca331.html
--
-- Objective:
--   Provide rule-based synthetic user cohorts and chronologically structured
--   interaction history (Wishlist = 0.5, Delivered Purchase = 1.0) so that:
--     1. The Recommendation pipeline extraction query (_PRODUCTS_SQL & _INTERACTIONS_SQL)
--        extracts a rich, consistent, and noise-controlled training snapshot.
--     2. Temporal warm-user evaluation (80/20 train-holdout split) evaluates
--        warm users with novel items in their preference category, achieving
--        reproducible and valid metrics (NDCG@10 > baseline, evaluated_users >= 5).
--     3. Preserves full commerce relational integrity: users, addresses, orders,
--        shop orders, order items, delivery status histories, payments, shipments,
--        reviews, and wishlists.
--
-- Cohort Breakdown (120 Synthetic Users):
--   - Cohort 1 (Users 1-80): Stable Preference Cohort (8 clusters x 10 users).
--       Primary category (70%), secondary category (20%), exploration (10%).
--       10 training events in days [-80, -22], 3 novel holdout events in days [-14, -2].
--   - Cohort 2 (Users 81-100): Preference Drift Cohort (20 users).
--       Interest shifts from Category A in early period to Category B in late period.
--   - Cohort 3 (Users 101-110): Cold-start / Late Arrival Cohort (10 users).
--       5 users with 0 events; 5 users with 1-2 events only in the final 3 days.
--   - Cohort 4 (Users 111-120): Casual / Sparse Interaction Cohort (10 users).
--       1-2 sparse interactions across the 90-day timeline.
-- =============================================================================

BEGIN;

-- -----------------------------------------------------------------------------
-- 1. SYNTHETIC USERS (120 Users)
-- Uses isolated UUID namespace (00000004-...), .invalid email domain, no real PII
-- -----------------------------------------------------------------------------
INSERT INTO users (
    id, email, phone, password_hash, full_name, avatar_url,
    status, email_verified_at, created_at, updated_at
)
SELECT ('00000004-0000-0000-0001-' || lpad(u::text, 12, '0'))::uuid,
       'synthetic.user.' || lpad(u::text, 4, '0') || '@synthetic.invalid',
       '0977' || lpad(u::text, 6, '0'),
       '$argon2id$v=19$m=65536,t=3,p=4$wij5/HQQzPArA1RgaQogcg$dazDD7SwhqHyNXiV7xPJrQF7kAs6Wxl9vVMsst/NhdI',
       'Synthetic ML User ' || lpad(u::text, 3, '0'),
       'https://api.dicebear.com/7.x/bottts/svg?seed=synthetic_ml_' || u,
       'active',
       NOW() - INTERVAL '95 days',
       NOW() - INTERVAL '95 days',
       NOW() - INTERVAL '95 days'
FROM generate_series(1, 120) AS s(u)
ON CONFLICT (id) DO NOTHING;

-- Assign CUSTOMER role to all 120 synthetic users
INSERT INTO user_roles (user_id, role_id)
SELECT u.id, r.id
FROM (
  SELECT ('00000004-0000-0000-0001-' || lpad(s.u::text, 12, '0'))::uuid AS id
  FROM generate_series(1, 120) AS s(u)
) u
CROSS JOIN (
  SELECT id FROM roles WHERE code = 'CUSTOMER' LIMIT 1
) r
ON CONFLICT (user_id, role_id) DO NOTHING;

-- Default shipping address for all 120 synthetic users
INSERT INTO user_addresses (
    id, user_id, recipient_name, recipient_phone,
    province, district, ward, address_line, is_default,
    created_at, updated_at
)
SELECT ('00000004-0000-0000-0008-' || lpad(u::text, 12, '0'))::uuid,
       ('00000004-0000-0000-0001-' || lpad(u::text, 12, '0'))::uuid,
       'Synthetic ML User ' || lpad(u::text, 3, '0'),
       '0977' || lpad(u::text, 6, '0'),
       (ARRAY['TP. Hồ Chí Minh', 'Hà Nội', 'Đà Nẵng', 'Cần Thơ', 'Bình Dương'])[((u - 1) % 5) + 1],
       'Quận ' || (((u - 1) % 9) + 1)::text,
       'Phường ' || (((u - 1) % 15) + 1)::text,
       'Khu thực nghiệm Recommendation số ' || (u * 5)::text,
       TRUE,
       NOW() - INTERVAL '95 days',
       NOW() - INTERVAL '95 days'
FROM generate_series(1, 120) AS s(u)
ON CONFLICT (id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 2. TEMPORARY EVENT PLANNING TABLE
-- Joins approved catalog items with cohort preference schedules
-- -----------------------------------------------------------------------------
CREATE TEMPORARY TABLE _ml_planned_events (
    event_id SERIAL PRIMARY KEY,
    user_id UUID NOT NULL,
    product_id UUID NOT NULL,
    shop_id UUID NOT NULL,
    variant_id UUID NOT NULL,
    product_name VARCHAR(255) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    unit_price NUMERIC(18,2) NOT NULL,
    event_type VARCHAR(20) NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL
) ON COMMIT DROP;

WITH category_ranks AS (
  SELECT id AS category_id,
         ROW_NUMBER() OVER (ORDER BY id) AS cat_idx
  FROM categories
  WHERE is_active IS TRUE
),
approved_catalog AS (
  SELECT p.id AS product_id,
         cr.cat_idx,
         p.shop_id,
         v.id AS variant_id,
         p.name AS product_name,
         v.sku AS sku,
         v.price AS unit_price,
         ROW_NUMBER() OVER (PARTITION BY cr.cat_idx ORDER BY p.id) AS cat_item_num
  FROM products p
  JOIN category_ranks cr ON cr.category_id = p.category_id
  JOIN product_variants v ON v.product_id = p.id
  JOIN inventories i ON i.variant_id = v.id
  JOIN shops s ON s.id = p.shop_id
  WHERE p.status = 'approved'
    AND s.status = 'active'
    AND s.is_on_vacation IS FALSE
    AND v.is_active IS TRUE
    AND i.quantity_on_hand > i.quantity_reserved
),
raw_event_specs AS (
  -- ---------------------------------------------------------------------------
  -- Cohort 1: 80 Stable Users (u = 1 to 80)
  -- Training period (steps 1 to 10): 7 primary, 2 secondary, 1 exploratory
  -- Spread across days [-80, -22]
  -- ---------------------------------------------------------------------------
  SELECT s.u,
         step,
         CASE
           WHEN step <= 7 THEN ((s.u - 1) % 10) + 1
           WHEN step <= 9 THEN ((((s.u - 1) % 10) + 1) % 10) + 1
           ELSE (((((s.u - 1) % 10) + 1) + 3) % 10) + 1
         END AS cat_idx,
         CASE
           WHEN step <= 7 THEN ((step - 1 + (s.u % 7)) % 14) + 1
           WHEN step <= 9 THEN ((step - 8 + (s.u % 5)) % 14) + 1
           ELSE ((s.u % 11) % 14) + 1
         END AS cat_item_num,
         CASE
           WHEN step IN (2, 4, 6, 8) THEN 'purchase'
           ELSE 'wishlist'
         END AS event_type,
         CASE
           WHEN step <= 7 THEN (NOW() - INTERVAL '80 days') + (step * INTERVAL '7 days') + (s.u * INTERVAL '15 minutes')
           WHEN step <= 9 THEN (NOW() - INTERVAL '35 days') + ((step - 7) * INTERVAL '4 days') + (s.u * INTERVAL '15 minutes')
           ELSE (NOW() - INTERVAL '22 days') + (s.u * INTERVAL '15 minutes')
         END AS occurred_at
  FROM generate_series(1, 80) AS s(u)
  CROSS JOIN generate_series(1, 10) AS st(step)

  UNION ALL

  -- ---------------------------------------------------------------------------
  -- Cohort 1: 80 Stable Users (u = 1 to 80)
  -- Holdout period (steps 11 to 13): 2 novel primary, 1 novel secondary
  -- Items 16, 17, 18 are novel (never appeared in training)
  -- Spread across days [-14, -2]
  -- ---------------------------------------------------------------------------
  SELECT s.u,
         step,
         CASE
           WHEN step <= 12 THEN ((s.u - 1) % 10) + 1
           ELSE ((((s.u - 1) % 10) + 1) % 10) + 1
         END AS cat_idx,
         CASE
           WHEN step = 11 THEN 16
           WHEN step = 12 THEN 17
           ELSE 18
         END AS cat_item_num,
         CASE
           WHEN step = 11 THEN 'purchase'
           ELSE 'wishlist'
         END AS event_type,
         CASE
           WHEN step = 11 THEN (NOW() - INTERVAL '14 days') + (s.u * INTERVAL '15 minutes')
           WHEN step = 12 THEN (NOW() - INTERVAL '8 days') + (s.u * INTERVAL '15 minutes')
           ELSE (NOW() - INTERVAL '2 days') + (s.u * INTERVAL '15 minutes')
         END AS occurred_at
  FROM generate_series(1, 80) AS s(u)
  CROSS JOIN generate_series(11, 13) AS st(step)

  UNION ALL

  -- ---------------------------------------------------------------------------
  -- Cohort 2: 20 Preference Drift Users (u = 81 to 100)
  -- Training period (steps 1 to 6) in early category
  -- ---------------------------------------------------------------------------
  SELECT s.u,
         step,
         ((s.u - 1) % 10) + 1 AS cat_idx,
         ((step - 1 + (s.u % 5)) % 14) + 1 AS cat_item_num,
         CASE WHEN step % 2 = 1 THEN 'purchase' ELSE 'wishlist' END AS event_type,
         (NOW() - INTERVAL '80 days') + (step * INTERVAL '9 days') + (s.u * INTERVAL '15 minutes') AS occurred_at
  FROM generate_series(81, 100) AS s(u)
  CROSS JOIN generate_series(1, 6) AS st(step)

  UNION ALL

  -- ---------------------------------------------------------------------------
  -- Cohort 2: 20 Preference Drift Users (u = 81 to 100)
  -- Holdout period (steps 7 to 9) shifted to drifted category
  -- ---------------------------------------------------------------------------
  SELECT s.u,
         step,
         ((((s.u - 1) % 10) + 5) % 10) + 1 AS cat_idx,
         15 + (step - 6) AS cat_item_num,
         CASE WHEN step = 7 THEN 'purchase' ELSE 'wishlist' END AS event_type,
         (NOW() - INTERVAL '14 days') + ((step - 6) * INTERVAL '4 days') + (s.u * INTERVAL '15 minutes') AS occurred_at
  FROM generate_series(81, 100) AS s(u)
  CROSS JOIN generate_series(7, 9) AS st(step)

  UNION ALL

  -- ---------------------------------------------------------------------------
  -- Cohort 3: 5 Cold-Start Users with Late Arrivals (u = 106 to 110)
  -- Users 101 to 105 have 0 events (pure cold start)
  -- ---------------------------------------------------------------------------
  SELECT s.u,
         1 AS step,
         1 AS cat_idx,
         (s.u - 105) AS cat_item_num,
         'wishlist' AS event_type,
         (NOW() - INTERVAL '3 days') + (s.u * INTERVAL '30 minutes') AS occurred_at
  FROM generate_series(106, 110) AS s(u)

  UNION ALL

  -- ---------------------------------------------------------------------------
  -- Cohort 4: 10 Casual Users with Sparse Interactions (u = 111 to 120)
  -- 1 sparse event in training, 1 sparse event in holdout
  -- ---------------------------------------------------------------------------
  SELECT s.u,
         step,
         ((s.u - 1) % 10) + 1 AS cat_idx,
         CASE WHEN step = 1 THEN 1 ELSE 19 END AS cat_item_num,
         CASE WHEN step = 1 THEN 'wishlist' ELSE 'purchase' END AS event_type,
         CASE
           WHEN step = 1 THEN (NOW() - INTERVAL '50 days') + (s.u * INTERVAL '1 hour')
           ELSE (NOW() - INTERVAL '5 days') + (s.u * INTERVAL '1 hour')
         END AS occurred_at
  FROM generate_series(111, 120) AS s(u)
  CROSS JOIN generate_series(1, 2) AS st(step)
)
INSERT INTO _ml_planned_events (
    user_id, product_id, shop_id, variant_id,
    product_name, sku, unit_price, event_type, occurred_at
)
SELECT ('00000004-0000-0000-0001-' || lpad(res.u::text, 12, '0'))::uuid AS user_id,
       ac.product_id,
       ac.shop_id,
       ac.variant_id,
       ac.product_name,
       ac.sku,
       ac.unit_price,
       res.event_type,
       res.occurred_at
FROM raw_event_specs res
JOIN approved_catalog ac
  ON ac.cat_idx = res.cat_idx
 AND ac.cat_item_num = res.cat_item_num
ORDER BY res.occurred_at, res.u, res.step;

-- -----------------------------------------------------------------------------
-- 3. INSERT WISHLISTS (Weight = 0.5 in Extractor)
-- -----------------------------------------------------------------------------
INSERT INTO wishlists (user_id, product_id, created_at)
SELECT user_id, product_id, occurred_at
FROM _ml_planned_events
WHERE event_type = 'wishlist'
ON CONFLICT (user_id, product_id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 4. INSERT ORDERS & DELIVERED PURCHASES (Weight = 1.0 in Extractor)
-- Preserves full commerce relational hierarchy:
--   orders -> shop_orders -> order_items -> order_status_histories
-- -----------------------------------------------------------------------------
INSERT INTO orders (
    id, order_number, user_id, status, total_amount,
    shipping_address_snapshot, idempotency_key, checkout_request_hash,
    shipping_amount, shipping_policy, created_at, updated_at
)
SELECT ('00000004-0000-0000-0020-' || lpad(event_id::text, 12, '0'))::uuid,
       'ML-ORD-' || lpad(event_id::text, 8, '0'),
       user_id,
       'COMPLETED',
       unit_price,
       json_build_object(
         'recipient_name', 'Synthetic ML User',
         'recipient_phone', '0977000000',
         'province', 'TP. Hồ Chí Minh',
         'district', 'Quận 1',
         'ward', 'Phường Bến Nghé',
         'address_line', 'Khu vực thử nghiệm Recommendation'
       ),
       ('00000004-0000-0000-0099-' || lpad(event_id::text, 12, '0'))::uuid,
       md5('ml_hash_' || event_id::text),
       0.00,
       'FREE_SHIPPING',
       occurred_at - INTERVAL '1 day',
       occurred_at
FROM _ml_planned_events
WHERE event_type = 'purchase'
ON CONFLICT (id) DO NOTHING;

INSERT INTO shop_orders (
    id, order_id, shop_id, status, subtotal_amount, created_at, updated_at
)
SELECT ('00000004-0000-0000-0021-' || lpad(event_id::text, 12, '0'))::uuid,
       ('00000004-0000-0000-0020-' || lpad(event_id::text, 12, '0'))::uuid,
       shop_id,
       'DELIVERED',
       unit_price,
       occurred_at - INTERVAL '1 day',
       occurred_at
FROM _ml_planned_events
WHERE event_type = 'purchase'
ON CONFLICT (id) DO NOTHING;

INSERT INTO order_items (
    id, shop_order_id, product_id, variant_id,
    product_name, sku_snapshot, attributes_snapshot,
    unit_price, quantity, total_amount
)
SELECT ('00000004-0000-0000-0022-' || lpad(event_id::text, 12, '0'))::uuid,
       ('00000004-0000-0000-0021-' || lpad(event_id::text, 12, '0'))::uuid,
       product_id,
       variant_id,
       product_name,
       sku,
       json_build_object('color', 'Standard', 'synthetic', true),
       unit_price,
       1,
       unit_price
FROM _ml_planned_events
WHERE event_type = 'purchase'
ON CONFLICT (id) DO NOTHING;

-- Order status history record marks the purchase event as DELIVERED at occurred_at
INSERT INTO order_status_histories (
    id, shop_order_id, changed_by, old_status, new_status, changed_at
)
SELECT ('00000004-0000-0000-0023-' || lpad(event_id::text, 12, '0'))::uuid,
       ('00000004-0000-0000-0021-' || lpad(event_id::text, 12, '0'))::uuid,
       COALESCE(
         (SELECT id FROM users WHERE email LIKE '%admin%' LIMIT 1),
         ('00000003-0000-0000-0001-000000000002')::uuid
       ),
       'PROCESSING',
       'DELIVERED',
       occurred_at
FROM _ml_planned_events
WHERE event_type = 'purchase'
ON CONFLICT (id) DO NOTHING;

-- Complementary payment and shipment fulfillment records
INSERT INTO payments (
    id, order_id, method, amount, status, created_at, updated_at
)
SELECT ('00000004-0000-0000-0024-' || lpad(event_id::text, 12, '0'))::uuid,
       ('00000004-0000-0000-0020-' || lpad(event_id::text, 12, '0'))::uuid,
       'COD',
       unit_price,
       'COMPLETED',
       occurred_at,
       occurred_at
FROM _ml_planned_events
WHERE event_type = 'purchase'
ON CONFLICT (id) DO NOTHING;

INSERT INTO shipments (
    id, shop_order_id, tracking_number, carrier, status, created_at, updated_at
)
SELECT ('00000004-0000-0000-0025-' || lpad(event_id::text, 12, '0'))::uuid,
       ('00000004-0000-0000-0021-' || lpad(event_id::text, 12, '0'))::uuid,
       'MLSHIP' || lpad(event_id::text, 10, '0'),
       'GiaoHangNhanh',
       'DELIVERED',
       occurred_at,
       occurred_at
FROM _ml_planned_events
WHERE event_type = 'purchase'
ON CONFLICT (id) DO NOTHING;

INSERT INTO product_reviews (
    id, user_id, product_id, order_item_id, rating, comment, status, created_at, updated_at
)
SELECT ('00000004-0000-0000-0026-' || lpad(event_id::text, 12, '0'))::uuid,
       user_id,
       product_id,
       ('00000004-0000-0000-0022-' || lpad(event_id::text, 12, '0'))::uuid,
       5,
       'Sản phẩm mô phỏng đạt chất lượng tốt theo sở thích người dùng.',
       'approved',
       occurred_at + INTERVAL '2 hours',
       occurred_at + INTERVAL '2 hours'
FROM _ml_planned_events
WHERE event_type = 'purchase' AND event_id % 2 = 0
ON CONFLICT (order_item_id) DO NOTHING;

COMMIT;

