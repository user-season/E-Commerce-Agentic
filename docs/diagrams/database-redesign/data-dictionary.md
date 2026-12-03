# Từ điển dữ liệu và kiểm chứng ERD

Ngày đối chiếu: 03/12/2026. Nguồn: SQLAlchemy ORM hiện tại, trích xuất offline; không kết nối hoặc thay đổi cơ sở dữ liệu.

**45 bảng, 309 cột, 57 khóa ngoại SQL.** Các liên kết Recommendation dùng nét đứt vì metadata không khai báo ForeignKey SQL.

Ký hiệu chân quạ theo [tài liệu chính thức draw.io](https://www.drawio.com/docs/tutorials/crows-foot-notation). Vòng tròn: tối thiểu 0; vạch: 1; chân quạ: nhiều. Phía cha bắt buộc nếu FK NOT NULL. Phía con tối đa 1 nếu FK là khóa duy nhất một cột; còn lại là nhiều. Số con tối thiểu 0 vì FK không bắt buộc cha phải có con.

Bảng có chữ “tham chiếu” chỉ lặp PK để thể hiện quan hệ xuyên phân hệ. Mọi bảng và thuộc tính đều có bản đầy đủ trong các hình chi tiết. Hình 4.11 chỉ chọn các thực thể chính.

## brands

Nguồn: `ecom-backend/app/modules/catalog/models.py:17`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| name | VARCHAR(150) |  | Không |  |
| slug | VARCHAR(180) | UQ | Không |  |

UNIQUE: (slug).

## categories

Nguồn: `ecom-backend/app/modules/catalog/models.py:9`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| parent_id | UUID | FK | Có | categories.id |
| name | VARCHAR(150) |  | Không |  |
| slug | VARCHAR(180) | UQ | Không |  |
| is_active | BOOLEAN |  | Không |  |

UNIQUE: (slug).

## permissions

Nguồn: `ecom-backend/app/modules/access/models.py:13`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| code | VARCHAR(100) | UQ | Không |  |
| description | TEXT |  | Có |  |

UNIQUE: (code).

## roles

Nguồn: `ecom-backend/app/modules/access/models.py:7`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| code | VARCHAR(50) | UQ | Không |  |
| name | VARCHAR(100) |  | Không |  |

UNIQUE: (code).

## users

Nguồn: `ecom-backend/app/modules/users/user_models.py:8`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| email | VARCHAR(255) | UQ | Không |  |
| password_hash | TEXT |  | Không |  |
| full_name | VARCHAR(150) |  | Không |  |
| phone | VARCHAR(20) | UQ | Có |  |
| avatar_url | TEXT |  | Có |  |
| status | VARCHAR(20) |  | Không |  |
| email_verified_at | TIMESTAMP WITH TIME ZONE |  | Có |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| updated_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

UNIQUE: (phone); (email).

## assistant_conversations

Nguồn: `ecom-backend/app/modules/assistant/models.py:29`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| owner_id | UUID | FK | Không | users.id; ON DELETE CASCADE |
| mode | VARCHAR(20) |  | Không |  |
| state | JSONB |  | Không |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| updated_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

CHECK: `mode IN ('customer', 'seller', 'admin')`.

## audit_logs

Nguồn: `ecom-backend/app/modules/admin/models.py:9`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| actor_id | UUID | FK | Không | users.id |
| action | VARCHAR(100) |  | Không |  |
| entity_type | VARCHAR(50) |  | Không |  |
| entity_id | UUID |  | Không |  |
| detail | JSON |  | Không |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

## auth_accounts

Nguồn: `ecom-backend/app/modules/auth/auth_models.py:23`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| user_id | UUID | FK | Không | users.id |
| provider | VARCHAR(30) |  | Không |  |
| provider_user_id | VARCHAR(255) |  | Không |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| updated_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

UNIQUE: (provider, provider_user_id).

## carts

Nguồn: `ecom-backend/app/modules/carts/models.py:7`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| user_id | UUID | FK, UQ | Không | users.id |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| updated_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

UNIQUE: (user_id).

## dataset_extraction_jobs

Nguồn: `ecom-backend/app/modules/recommendation/models.py:12`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| requested_by | UUID | FK | Không | users.id |
| dataset_id | VARCHAR(80) | UQ | Không |  |
| lookback_days | INTEGER |  | Không |  |
| status | VARCHAR(20) |  | Không |  |
| stage | VARCHAR(40) |  | Không |  |
| result | JSON |  | Có |  |
| error | VARCHAR(2000) |  | Có |  |
| events | JSON |  | Không |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| started_at | TIMESTAMP WITH TIME ZONE |  | Có |  |
| heartbeat_at | TIMESTAMP WITH TIME ZONE |  | Có |  |
| finished_at | TIMESTAMP WITH TIME ZONE |  | Có |  |

UNIQUE: (dataset_id).

## orders

Nguồn: `ecom-backend/app/modules/orders/models.py:9`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| idempotency_key | UUID |  | Có |  |
| checkout_request_hash | VARCHAR(64) |  | Có |  |
| shipping_amount | NUMERIC(18, 2) |  | Không |  |
| shipping_policy | VARCHAR(30) |  | Không |  |
| order_number | VARCHAR(40) | UQ | Không |  |
| user_id | UUID | FK | Không | users.id |
| status | VARCHAR(30) |  | Không |  |
| total_amount | NUMERIC(18, 2) |  | Không |  |
| shipping_address_snapshot | JSON |  | Không |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| updated_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

UNIQUE: (order_number); (user_id, idempotency_key).

## refresh_sessions

Nguồn: `ecom-backend/app/modules/auth/auth_models.py:11`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| user_id | UUID | FK | Không | users.id; ON DELETE CASCADE |
| token_hash | VARCHAR(64) | UQ | Không |  |
| expires_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| revoked_at | TIMESTAMP WITH TIME ZONE |  | Có |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| updated_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

UNIQUE: (token_hash).

## role_permissions

Nguồn: `ecom-backend/app/modules/access/models.py:25`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| role_id | UUID | PK, FK | Không | roles.id |
| permission_id | UUID | PK, FK | Không | permissions.id |

## seller_applications

Nguồn: `ecom-backend/app/modules/sellers/seller_models.py:44`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| applicant_id | UUID | FK | Không | users.id |
| shop_name | VARCHAR(200) |  | Không |  |
| slug | VARCHAR(220) |  | Không |  |
| business_type | VARCHAR(20) |  | Không |  |
| status | VARCHAR(20) |  | Không |  |
| reviewed_by | UUID | FK | Có | users.id |
| rejection_reason | TEXT |  | Có |  |
| reviewed_at | TIMESTAMP WITH TIME ZONE |  | Có |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| updated_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

CHECK: `business_type IN ('individual', 'company')`; `status IN ('pending', 'approved', 'rejected')`.

## shops

Nguồn: `ecom-backend/app/modules/sellers/seller_models.py:8`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| owner_id | UUID | FK | Không | users.id |
| name | VARCHAR(200) |  | Không |  |
| slug | VARCHAR(220) | UQ | Không |  |
| description | TEXT |  | Có |  |
| logo_url | TEXT |  | Có |  |
| banner_url | TEXT |  | Có |  |
| status | VARCHAR(30) |  | Không |  |
| is_on_vacation | BOOLEAN |  | Không |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| updated_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

UNIQUE: (slug).

## training_jobs

Nguồn: `ecom-backend/app/modules/recommendation/models.py:32`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| requested_by | UUID | FK | Không | users.id |
| dataset_id | VARCHAR(80) |  | Không |  |
| max_features | INTEGER |  | Không |  |
| k | INTEGER |  | Không |  |
| status | VARCHAR(20) |  | Không |  |
| stage | VARCHAR(40) |  | Không |  |
| worker_id | VARCHAR(120) |  | Có |  |
| result | JSON |  | Có |  |
| error | VARCHAR(2000) |  | Có |  |
| events | JSON |  | Không |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| started_at | TIMESTAMP WITH TIME ZONE |  | Có |  |
| heartbeat_at | TIMESTAMP WITH TIME ZONE |  | Có |  |
| finished_at | TIMESTAMP WITH TIME ZONE |  | Có |  |

## user_addresses

Nguồn: `ecom-backend/app/modules/users/user_models.py:19`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| user_id | UUID | FK | Không | users.id |
| recipient_name | VARCHAR(150) |  | Không |  |
| recipient_phone | VARCHAR(20) |  | Không |  |
| province | VARCHAR(100) |  | Không |  |
| district | VARCHAR(100) |  | Không |  |
| ward | VARCHAR(100) |  | Không |  |
| address_line | TEXT |  | Không |  |
| is_default | BOOLEAN |  | Không |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| updated_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

Chỉ mục UNIQUE có điều kiện: `uq_user_default_address (user_id) WHERE is_default = TRUE` (PostgreSQL). Chỉ giới hạn một địa chỉ mặc định cho mỗi người dùng; người dùng vẫn có thể có nhiều địa chỉ.

## user_notifications

Nguồn: `ecom-backend/app/modules/notifications/models.py:10`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| user_id | UUID | FK | Không | users.id; ON DELETE CASCADE |
| category | VARCHAR(40) |  | Không |  |
| title | VARCHAR(200) |  | Không |  |
| body | TEXT |  | Không |  |
| link_url | VARCHAR(500) |  | Có |  |
| is_read | BOOLEAN |  | Không |  |
| read_at | TIMESTAMP WITH TIME ZONE |  | Có |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| updated_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

## user_roles

Nguồn: `ecom-backend/app/modules/access/models.py:19`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| user_id | UUID | PK, FK | Không | users.id |
| role_id | UUID | PK, FK | Không | roles.id |

## assistant_messages

Nguồn: `ecom-backend/app/modules/assistant/models.py:60`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | BIGINT | PK | Không |  |
| conversation_id | UUID | FK | Không | assistant_conversations.id; ON DELETE CASCADE |
| role | VARCHAR(20) |  | Không |  |
| content | TEXT |  | Không |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

CHECK: `role IN ('user', 'assistant')`.

## assistant_turn_metrics

Nguồn: `ecom-backend/app/modules/assistant/models.py:81`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| trace_id | VARCHAR(64) | UQ | Không |  |
| conversation_id | UUID | FK | Có | assistant_conversations.id; ON DELETE SET NULL |
| owner_id | UUID | FK | Có | users.id; ON DELETE SET NULL |
| mode | VARCHAR(20) |  | Không |  |
| status | VARCHAR(20) |  | Không |  |
| error_type | VARCHAR(80) |  | Có |  |
| model | VARCHAR(100) |  | Không |  |
| prompt_version | VARCHAR(40) |  | Không |  |
| duration_ms | INTEGER |  | Không |  |
| tool_rounds | SMALLINT |  | Không |  |
| tools_used | JSONB |  | Không |  |
| tool_errors | SMALLINT |  | Không |  |
| input_tokens | INTEGER |  | Không |  |
| output_tokens | INTEGER |  | Không |  |
| cached_tokens | INTEGER |  | Không |  |
| products_returned | SMALLINT |  | Không |  |
| shops_returned | SMALLINT |  | Không |  |
| user_feedback | VARCHAR(10) |  | Có |  |
| feedback_note | VARCHAR(500) |  | Có |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

UNIQUE: (trace_id).

CHECK: `status IN ('ok', 'error')`; `mode IN ('customer', 'seller', 'admin')`.

## followed_shops

Nguồn: `ecom-backend/app/modules/users/user_models.py:43`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| user_id | UUID | PK, FK | Không | users.id |
| shop_id | UUID | PK, FK | Không | shops.id |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

## payments

Nguồn: `ecom-backend/app/modules/payments/models.py:8`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| order_id | UUID | FK | Không | orders.id |
| method | VARCHAR(30) |  | Không |  |
| amount | NUMERIC(18, 2) |  | Không |  |
| status | VARCHAR(30) |  | Không |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| updated_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

## products

Nguồn: `ecom-backend/app/modules/catalog/models.py:23`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| shop_id | UUID | FK | Không | shops.id |
| category_id | UUID | FK | Không | categories.id |
| brand_id | UUID | FK | Có | brands.id |
| name | VARCHAR(255) |  | Không |  |
| slug | VARCHAR(300) |  | Không |  |
| description | TEXT |  | Có |  |
| status | VARCHAR(30) |  | Không |  |
| published_at | TIMESTAMP WITH TIME ZONE |  | Có |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| updated_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

UNIQUE: (shop_id, slug).

## shop_conversations

Nguồn: `ecom-backend/app/modules/sellers/seller_models.py:29`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| shop_id | UUID | FK | Không | shops.id |
| customer_id | UUID | FK | Không | users.id |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| updated_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

UNIQUE: (shop_id, customer_id).

## shop_members

Nguồn: `ecom-backend/app/modules/sellers/seller_models.py:20`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| shop_id | UUID | FK | Không | shops.id |
| user_id | UUID | FK | Không | users.id |
| role | VARCHAR(30) |  | Không |  |
| status | VARCHAR(20) |  | Không |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| updated_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

UNIQUE: (shop_id, user_id).

## shop_orders

Nguồn: `ecom-backend/app/modules/orders/models.py:24`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| order_id | UUID | FK | Không | orders.id |
| shop_id | UUID | FK | Không | shops.id |
| status | VARCHAR(30) |  | Không |  |
| subtotal_amount | NUMERIC(18, 2) |  | Không |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| updated_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

UNIQUE: (order_id, shop_id).

## order_status_histories

Nguồn: `ecom-backend/app/modules/orders/models.py:46`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| shop_order_id | UUID | FK | Không | shop_orders.id |
| changed_by | UUID | FK | Không | users.id |
| old_status | VARCHAR(30) |  | Không |  |
| new_status | VARCHAR(30) |  | Không |  |
| changed_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

## product_embeddings

Nguồn: `ecom-backend/app/modules/catalog/embedding_models.py:58`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| product_id | UUID | PK, FK | Không | products.id; ON DELETE CASCADE |
| model | VARCHAR(120) |  | Không |  |
| content_hash | VARCHAR(64) |  | Không |  |
| embedding | vector(1536) |  | Không |  |
| updated_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

## product_moderations

Nguồn: `ecom-backend/app/modules/catalog/models.py:56`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| product_id | UUID | FK | Không | products.id |
| moderator_id | UUID | FK | Không | users.id |
| decision | VARCHAR(20) |  | Không |  |
| reason | TEXT |  | Có |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

## product_variants

Nguồn: `ecom-backend/app/modules/catalog/models.py:38`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| product_id | UUID | FK | Không | products.id |
| sku | VARCHAR(100) |  | Không |  |
| price | NUMERIC(18, 2) |  | Không |  |
| attributes | JSON |  | Không |  |
| is_active | BOOLEAN |  | Không |  |

UNIQUE: (product_id, sku).

CHECK: `price >= 0`.

## shipments

Nguồn: `ecom-backend/app/modules/shipping/models.py:7`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| shop_order_id | UUID | FK | Không | shop_orders.id |
| tracking_number | VARCHAR(100) |  | Có |  |
| carrier | VARCHAR(100) |  | Có |  |
| status | VARCHAR(30) |  | Không |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| updated_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

## shop_messages

Nguồn: `ecom-backend/app/modules/sellers/seller_models.py:36`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| conversation_id | UUID | FK | Không | shop_conversations.id; ON DELETE CASCADE |
| sender_id | UUID | FK | Không | users.id |
| body | TEXT |  | Không |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

## wishlists

Nguồn: `ecom-backend/app/modules/users/user_models.py:36`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| user_id | UUID | PK, FK | Không | users.id |
| product_id | UUID | PK, FK | Không | products.id |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

## cart_items

Nguồn: `ecom-backend/app/modules/carts/models.py:12`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| cart_id | UUID | FK | Không | carts.id |
| variant_id | UUID | FK | Không | product_variants.id |
| quantity | INTEGER |  | Không |  |

UNIQUE: (cart_id, variant_id).

CHECK: `quantity > 0`.

## inventories

Nguồn: `ecom-backend/app/modules/inventory/models.py:8`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| variant_id | UUID | FK, UQ | Không | product_variants.id |
| quantity_on_hand | INTEGER |  | Không |  |
| quantity_reserved | INTEGER |  | Không |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| updated_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

UNIQUE: (variant_id).

CHECK: `quantity_reserved >= 0`; `quantity_reserved <= quantity_on_hand`; `quantity_on_hand >= 0`.

## inventory_movements

Nguồn: `ecom-backend/app/modules/inventory/models.py:20`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| variant_id | UUID | FK | Không | product_variants.id |
| quantity_delta | INTEGER |  | Không |  |
| movement_type | VARCHAR(30) |  | Không |  |
| reference_id | UUID |  | Có |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

## order_items

Nguồn: `ecom-backend/app/modules/orders/models.py:33`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| shop_order_id | UUID | FK | Không | shop_orders.id |
| product_id | UUID | FK | Không | products.id |
| variant_id | UUID | FK | Không | product_variants.id |
| product_name | VARCHAR(255) |  | Không |  |
| sku_snapshot | VARCHAR(100) |  | Không |  |
| attributes_snapshot | JSON |  | Không |  |
| unit_price | NUMERIC(18, 2) |  | Không |  |
| quantity | INTEGER |  | Không |  |
| total_amount | NUMERIC(18, 2) |  | Không |  |

## product_images

Nguồn: `ecom-backend/app/modules/catalog/models.py:48`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| product_id | UUID | FK | Không | products.id |
| variant_id | UUID | FK | Có | product_variants.id |
| url | TEXT |  | Không |  |
| sort_order | INTEGER |  | Không |  |

## product_reviews

Nguồn: `ecom-backend/app/modules/reviews/models.py:8`. Cơ sở dữ liệu: `commerce`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| id | UUID | PK | Không |  |
| user_id | UUID | FK | Không | users.id |
| product_id | UUID | FK | Không | products.id |
| order_item_id | UUID | FK, UQ | Không | order_items.id |
| rating | INTEGER |  | Không |  |
| comment | TEXT |  | Có |  |
| status | VARCHAR(20) |  | Không |  |
| seller_reply | TEXT |  | Có |  |
| seller_replied_at | TIMESTAMP WITH TIME ZONE |  | Có |  |
| seller_replied_by | UUID | FK | Có | users.id; ON DELETE SET NULL |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| updated_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

UNIQUE: (order_item_id).

CHECK: `rating BETWEEN 1 AND 5`.

## recommendation_datasets

Nguồn: `ecom-recommendation/app/infrastructure/metadata_db.py:19`. Cơ sở dữ liệu: `recommendation`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| dataset_id | VARCHAR(36) | PK | Không |  |
| object_key | VARCHAR(512) | UQ | Không |  |
| status | VARCHAR(32) |  | Không |  |
| metadata_json | JSON |  | Không |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

UNIQUE: (object_key).

## recommendation_deployments

Nguồn: `ecom-recommendation/app/infrastructure/metadata_db.py:49`. Cơ sở dữ liệu: `recommendation`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| environment | VARCHAR(32) | PK | Không |  |
| document | JSON |  | Không |  |

## recommendation_models

Nguồn: `ecom-recommendation/app/infrastructure/metadata_db.py:39`. Cơ sở dữ liệu: `recommendation`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| model_version | VARCHAR(100) | PK | Không |  |
| dataset_id | VARCHAR(36) |  | Không |  |
| object_key | VARCHAR(512) | UQ | Không |  |
| metadata_json | JSON |  | Không |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |

UNIQUE: (object_key).

## recommendation_training_jobs

Nguồn: `ecom-recommendation/app/infrastructure/metadata_db.py:29`. Cơ sở dữ liệu: `recommendation`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| job_id | VARCHAR(36) | PK | Không |  |
| dataset_id | VARCHAR(36) |  | Không |  |
| status | VARCHAR(32) |  | Không |  |
| created_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
| document | JSON |  | Không |  |

## recommendation_worker_heartbeats

Nguồn: `ecom-recommendation/app/infrastructure/metadata_db.py:56`. Cơ sở dữ liệu: `recommendation`.

| Trường | Kiểu SQL | Khóa | NULL | Tham chiếu |
|---|---|---|---|---|
| worker_id | VARCHAR(128) | PK | Không |  |
| status | VARCHAR(32) |  | Không |  |
| active_job_id | VARCHAR(36) |  | Có |  |
| last_seen_at | TIMESTAMP WITH TIME ZONE |  | Không |  |
