# NAOH Marketplace Backend (FastAPI)

A **working first iteration**, designed for the React NAOH storefront, seller center and admin panel. Multi-vendor orders are separated into `orders` and `shop_orders`. The project is modular and uses FastAPI, Pydantic v2, SQLAlchemy 2.x (sync sessions), Alembic, PostgreSQL, JWT, Argon2id password hashing and Docker Compose.

> Scope statement: this is **not** a complete production marketplace. The first version supports registration/password login, role-scoped shop access, seller application and admin approval, categories/brands, product/SKU and moderation, inventory, registered-user cart, COD checkout, shop order fulfillment, customer cancellation/receipt, verified reviews, basic favorites, basic admin dashboard. Not all prior wishlist features have endpoints yet; see the backlog below.

## Quick start — Windows PowerShell, Git Bash or terminal

1. From the repository root, create `.env` from `.env.example` **only if `.env` does not already exist**. Set strong values for `POSTGRES_PASSWORD`, `JWT_SECRET`, `RECOMMENDATION_API_KEY`, `AGENT_API_KEY`, Recommendation PostgreSQL credentials, and MinIO credentials. Never put private keys in a `VITE_` variable.
2. Create `ecom-recommendation/.env.recommendation` from its example file if missing. Only if you intend to enable the currently commented `agent` Compose service, also create `ecom-agent/.env.agent` from its example and set the OpenAI-compatible provider URL, API key, and model. If the provider runs on the host while agent is in Docker, use `host.docker.internal` rather than `localhost`.
3. **Before starting against an existing database**, follow [the migration safety guide](migrations/README.md). Compose runs `python -m alembic upgrade head` before starting the backend. A database with tables but no verified Alembic history must be backed up and reconciled first; never blindly stamp it or delete its volume.
4. Run `docker compose up -d --build --wait`. The Compose file starts PostgreSQL, MinIO, Recommendation API/worker, backend and Vite frontend. The `agent` service is currently commented out and does not start. Migration failures prevent the backend from starting. Demo SQL is not automatically executed; a new database gets schema only, not demo users/products or a trained model.
5. Open `http://localhost:5173` for the frontend, `http://localhost:8000/docs` for backend and `http://localhost:8001/docs` for Recommendation. Agent docs at `http://localhost:8002/docs` are available only after enabling its Compose service. `API_PORT` changes the published backend port and frontend browser API URL together. Backend health: `/health`; database readiness: `/ready`. Recommendation liveness: `/api/v1/health/live`; model readiness: `/api/v1/health/ready`.
6. Check `docker compose ps` and `docker compose logs --tail=100 backend recommendation recommendation-worker frontend` if startup fails. The frontend runs `npm ci` on startup and needs npm registry access. Recommendation liveness does not imply an active model; train and activate one separately. If enabling the agent, its `/health` only verifies process liveness, not provider credentials or availability.
7. To create the first admin explicitly, run `docker compose exec backend python -m scripts.create_admin`. The script prompts for credentials; there is no default admin account. Keep existing database credentials unchanged unless intentionally rotating them; changing `.env` does not change passwords in an existing PostgreSQL volume.

**Recommendation PostgreSQL Compose note:** the PostgreSQL container listens on port `5432`, while `RECOMMENDATION_POSTGRES_PORT` controls host-port publishing. Current Compose also interpolates this variable into service-to-service database URLs, which use the container network. If the Recommendation API or worker cannot connect, verify the in-network database URL uses container port `5432`; changing a host-published port should not change the container port.


### Run API locally without Docker

1. Create/activate a virtual environment and install the backend project dependencies.
2. Set `DATABASE_URL` in the environment.
3. Run `uvicorn app.main:app --reload`.

Docker Compose keeps PostgreSQL data in the persistent `ecommerce_data` named volume. For production, use managed secrets, TLS, backups, a reverse proxy, and migrations as a reviewed pre-deployment job.

## API groups (prefix: `/api/v1`)

| Actor | Endpoints | Implemented behavior |
|---|---|---|
| Guest | `GET /products`, `/products/{id}`, `/products/{id}/variants`, `/categories`, `/brands`, `/shops`, `/shops/search`, `/shops/{id}` | Public catalog with search, filtering (`category_id`, `brand`, `min_price`, `max_price`, `min_rating`, `min_sold`, `attributes`, `in_stock`, `shop_id`) and sorting (`newest`, `price_asc`, `price_desc`, `best_selling`, `top_rated`); approved products and active shops only |
| Guest | `GET /recommendations/products/{product_id}`, `POST /recommendations/items` | Item-based similar/co-purchase recommendations with delivered-sales popularity fallback |
| Auth | `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/change-password`, `GET /auth/me` | Short-lived JWT access token + DB-backed `httpOnly` `refresh_token` cookie rotation/revocation; email not verified automatically |
| Customer | `/users/me/addresses`, `/users/me/wishlists`, `/users/me/followed-shops` | Addresses, wishlist and followed shops |
| Customer | `/cart`, `/cart/items`, `POST /checkout/quote`, `POST /checkout`, `POST /checkout/direct/quote`, `POST /checkout/direct` | Registered-user cart and direct buy-now COD checkout with `quote_token` and `idempotency_key` protection |
| Customer | `GET /orders`, `/orders/{id}`, `POST /orders/shop-orders/{id}/cancel`, `/received` | Own order access and lifecycle |
| Customer | `GET /reviews/me`, `/reviews/candidates`, `/reviews/product/{id}`, `/reviews/product/{id}/summary`, `POST /reviews` | Verified delivered-item rating and public review summaries |
| Customer | `GET /recommendations/customer/me?limit=10&exclude_product_ids=<uuid>` | Personalized recommendations from authenticated customer's delivered purchase history, filtered by live catalog eligibility/stock with popularity fallback |
| Customer | `GET /notifications`, `PATCH /notifications/{id}`, `POST /notifications/read-all`, `DELETE /notifications/{id}` | In-app notifications feed and read-state management |
| Customer / Seller | `GET /messages/conversations`, `POST /shops/{id}/messages/conversations`, `GET /seller/shops/{id}/messages/conversations`, `GET/POST /messages/conversations/{id}/messages` | REST-based customer–shop messaging threads |
| Assistant (Internal / User) | `GET/DELETE /assistant/conversations...`, `GET /assistant/conversations/{id}/context`, `POST /assistant/conversations/{id}/turns`, `POST /assistant/telemetry/turns` | Persistent AI assistant conversations, structured state and turn telemetry (`context`/`turns`/`telemetry` require both user JWT and `X-Agent-API-Key`) |
| Seller | `POST /seller-applications`, `GET /seller-applications/me` | Submit and inspect seller application |
| Seller | `/seller/shops`, `PATCH /seller/shops/{id}`, `POST /seller/shops/{id}/members`, `GET /seller/shops/{id}/analytics` | Manage own shop (including vacation mode), invite members, and query shop KPI analytics |
| Seller | `/seller/products`, `/seller/shops/{id}/products`, `/seller/products/{id}`, `/seller/products/{id}/variants`, `/images`, `/submit`, `/seller/inventory/{variant_id}`, `/seller/inventory/shops/{id}/low-stock` | Manage own products/SKUs/images, adjust stock and query low-stock variants |
| Seller | `GET /seller/shops/{id}/orders`, `POST /seller/shop-orders/{id}/advance`, `/cancel`, `GET /seller/shops/{id}/reviews`, `POST /seller/shops/{id}/reviews/{review_id}/reply` | Shop-scoped order fulfillment/cancellation and review management/replies |
| Admin | `/admin/seller-applications`, `/admin/seller-applications/{id}`, `/admin/products/pending`, `/admin/products/{id}`, `/admin/products/{id}/moderate` | Inspect and approve/reject shops and products |
| Admin | `/admin/categories`, `/admin/brands`, `/admin/dashboard`, `/admin/orders`, `/admin/users`, `/admin/users/{id}`, `/admin/users/{id}/status`, `/admin/shops`, `/admin/shops/{id}`, `/admin/shops/{id}/status`, `/admin/audit-logs`, `/admin/audit-logs/export` | Platform operations, detail inspection, filtered audit logs and CSV export |
| Admin | `GET /admin/ai/overview`, `GET /admin/ai/turns` | AI Assistant usage, latency, token and error analytics |
| Admin | `POST/GET/DELETE /admin/recommendation/dataset-extractions`, `POST/GET /admin/recommendation/training-jobs`, `GET/DELETE /admin/recommendation/models/{version}`, `GET/PUT /admin/recommendation/deployments/active` | Export/delete dataset snapshots, submit/sync training jobs, manage model registry and activate/rollback active deployment |

Authentication contract: registration accepts `email`, `full_name`, and `password`; `confirm_password` is optional for API clients, but if provided it must match. Emails are normalized to lowercase and trimmed, and names are trimmed. Registration returns the created public user profile (`201`), duplicate emails return `409`, and invalid request fields return `422`. Login accepts `email` and `password`, normalizes the email, sets an `httpOnly` `refresh_token` cookie, returns a bearer access token on success, and returns `401` with a generic invalid-credentials message for invalid credentials or inactive accounts. `POST /auth/refresh` and `POST /auth/logout` verify the request `Origin` against `CORS_ORIGINS` and rotate/revoke DB-backed refresh sessions. `GET /auth/me` requires a valid bearer access token. Passwords and password hashes are never included in auth responses.

**Typical happy path:** register a Seller and Customer; first Admin logs in and creates a category; Seller submits an application; Admin approves it; Seller creates a product and a SKU; Seller submits for moderation; Admin approves; Customer saves address, adds SKU to cart, checks out with COD; Seller advances PENDING→CONFIRMED→PROCESSING→SHIPPED; Customer marks received; Customer reviews.

## Database and transaction policy

- Alembic owns schema changes (`0001_initial.py` through `0011_user_notifications.py`, covering core commerce, seller application fields, shop messaging, checkout safety/idempotency, recommendation extraction & training jobs, refresh sessions, assistant conversations, AI analytics & audit indexes, review seller replies, and user notifications). Existing Alembic-tracked databases run `python -m alembic upgrade head`. Never create DB tables at application startup.
- Bootstrap-created databases have no Alembic history and may not match revision `0001`. Do **not** run `alembic stamp 0001` or `upgrade head` against them without first taking a backup and reconciling the full schema against `0001`; the `0002` migration is not a general bootstrap-schema adoption migration. `CREATE TABLE IF NOT EXISTS` does not upgrade existing databases. For manual adoption, verify every baseline table/index/constraint, make schema-compatible changes, then stamp the verified baseline and upgrade; if uncertain, use a schema dump and a separately validated migration plan. PostgreSQL upgrade tests remain necessary before production.
- SQLAlchemy 2.x is intentionally **synchronous** in this version: FastAPI executes `def` route handlers in the threadpool. This is valid for modest traffic; services can later be converted to AsyncSession/psycopg async if beneficial.
- `inventory.quantity_reserved` locks items on checkout; shipment consumes reserved stock; customer or seller cancellation releases reservation. PostgreSQL `SELECT ... FOR UPDATE` protects concurrent checkouts. SQLite tests do **not** verify PostgreSQL locking behavior.
- All monetary amounts are `NUMERIC(18,2)`/`Decimal`. This first pass uses item subtotal only (`FREE_SHIPPING`): **carrier shipping fees, voucher discounts, tax and commission are not yet calculated**.
- COD payments remain `PENDING` after delivery until there is a verified cash/settlement workflow. No fake payment success.
- `orders` is customer-owned and can contain multiple `shop_orders`, one per seller. Product name/price/SKU are snapshotted on `order_items`.
- Owners and current shop members are authorized per shop. Granular employee permissions are a planned enhancement.

## Tests

```bash
pytest -q
```

Tests use SQLite in-memory (built-in driver) for quick API behavior checks. Before production, additionally run concurrent inventory/order integration tests against PostgreSQL. The production dependency `psycopg[binary]` is installed from `pyproject.toml`.

## Not implemented in v0.1 (intentional backlog)

- Google OAuth, phone OTP, verified email delivery, forgot/reset password, 2FA, and login attempt rate limiting.
- Full multi-role shop staff RBAC, KYC document upload, bank account verification, and seller violation/appeal flows.
- Media upload/S3/MinIO APIs for product/review assets, category attribute dictionaries, SEO media pipelines, backend flash sales, vouchers, loyalty points, and server-side search history. Recommendation uses MinIO for dataset/model artifact objects and PostgreSQL for shared job/model/deployment metadata in Compose, with a separate training worker and chronological offline evaluation. Evaluation metrics are informational only; quality-gated promotion and operational monitoring remain future work.
- Guest persisted cart, user account deletion and data export, payment providers (MoMo/VNPay/bank), trusted webhook signature checks, shipping provider API, carrier shipping charges, taxes, invoices, and COD collection reconciliation.
- Backend returns/refunds/complaint resolution, review image uploads, real-time WebSocket chat push (current shop messaging is REST-based), external push/email notification delivery (current notifications are in-app), advanced content moderation, and audit log emission from every sensitive operation.
- Production observability, infrastructure hardening, deadlock retry/serialization strategy, transactional outbox, and integration/load/security test suites.

These are **not stubbed as successful actions**. Implement each as a coherent module plus migration and tests.

## Skill references

Read and selectively apply the following skills on [skills.sh](https://skills.sh), after reviewing third-party source and security impact:

- Official FastAPI: https://www.skills.sh/fastapi/fastapi/fastapi
- Backend template: https://www.skills.sh/rebyteai-template/rebyte-skills/fastapi-backend-template
- Supabase PostgreSQL patterns: https://www.skills.sh/supabase/agent-skills/supabase-postgres-best-practices

`docs/architecture.md` explains module boundaries and transaction invariants. `AGENTS.md` contains optional install commands for Codex/Claude skills. The application does not execute any skill code at runtime.
