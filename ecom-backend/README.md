# NAOH Marketplace Backend (FastAPI)

A **working first iteration**, designed for the React NAOH storefront, seller center and admin panel. Multi-vendor orders are separated into `orders` and `shop_orders`. The project is modular and uses FastAPI, Pydantic v2, SQLAlchemy 2.x (sync sessions), Alembic, PostgreSQL, JWT, Argon2id password hashing and Docker Compose.

> Scope statement: this is **not** a complete production marketplace. The first version supports registration/password login, role-scoped shop access, seller application and admin approval, categories/brands, product/SKU and moderation, inventory, registered-user cart, COD checkout, shop order fulfillment, customer cancellation/receipt, verified reviews, basic favorites, basic admin dashboard. Not all prior wishlist features have endpoints yet; see the backlog below.

## Quick start — Windows PowerShell, Git Bash or terminal

1. From the repository root, copy env: `cp ecom-backend/.env.example .env` (PowerShell: `Copy-Item ecom-backend/.env.example .env`). Docker Compose reads this root `.env` for interpolation.
2. Set `POSTGRES_PASSWORD`, `JWT_SECRET` and `RECOMMENDER_DATABASE_URL` in the root `.env`. Use a SELECT-only account for the recommender source database. `RECOMMENDER_DATABASE_URL` must be reachable from Docker; on Docker Desktop, use `host.docker.internal` to reach a host database, or the Compose service name (for example `postgres`) for a database in the same Compose network.
3. Start the complete Docker stack: `docker compose up -d --build`. Compose starts PostgreSQL, the API and the `mlops` worker; the worker automatically processes admin extraction and training jobs. The API and worker share a persistent dataset volume so snapshots can be downloaded through the API.
4. For existing databases, follow [the migration safety guide](migrations/README.md). **Do not run migrations automatically on startup or stamp a raw-bootstrap database without full schema verification.**
5. To create the first admin, run `docker compose run --rm api python -m scripts.create_admin`. **Do not promote random public users to admin.**
6. Open http://127.0.0.1:8000/docs; health: http://127.0.0.1:8000/health.

To view worker logs: `docker compose logs -f mlops`. The worker polls the jobs table; if the source database URL is not configured or reachable, extraction jobs will fail and the reason appears in the job status/logs.

### Run API and worker locally without Docker

1. Create/activate a virtual environment and install the backend and MLOps package as described in their project setup.
2. Set `DATABASE_URL`, `RECOMMENDER_DATABASE_URL`, and optionally `RECOMMENDER_DATASET_DIR` in the environment.
3. Run `uvicorn app.main:app --reload` and, in another terminal, `ecom-training-worker`.

Docker Compose keeps PostgreSQL data in a persistent named volume. For production, use managed secrets, TLS, backups, a reverse proxy, and migrations as a reviewed pre-deployment job.

## API groups (prefix: `/api/v1`)

| Actor | Endpoints | Implemented behavior |
|---|---|---|
| Guest | `GET /products`, `/products/{id}`, `/products/{id}/variants`, `/categories`, `/brands`, `/shops` | Public catalog, approved products only |
| Customer | `POST /auth/register`, `/auth/login`, `GET /auth/me` | JWT auth; email not verified automatically |

Authentication contract: registration accepts `email`, `full_name`, and `password`; `confirm_password` is optional for API clients, but if provided it must match. Emails are normalized to lowercase and trimmed, and names are trimmed. Registration returns the created public user profile (`201`), duplicate emails return `409`, and invalid request fields return `422`. Login accepts `email` and `password`, normalizes the email, returns a bearer access token on success, and returns `401` with a generic invalid-credentials message for invalid credentials or inactive accounts. `GET /auth/me` requires that bearer token. Passwords and password hashes are never included in auth responses.
| Customer | `/users/me/addresses`, `/users/me/wishlists`, `/users/me/followed-shops` | Addresses and favorites |
| Customer | `/cart`, `/cart/items`, `POST /checkout` | Registered-user cart; COD only |
| Customer | `GET /orders`, `/orders/{id}`, `POST /orders/shop-orders/{id}/cancel`, `/received` | Own order access and lifecycle |
| Customer | `GET /reviews/product/{id}`, `POST /reviews` | Verified delivered-item rating |
| Seller | `POST /seller-applications`, `GET /seller-applications/me` | Submit seller application |
| Seller | `/seller/shops`, `/seller/products`, `/seller/inventory/{variant_id}` | Manage own shop, SKUs and stock |
| Seller | `GET /seller/shops/{id}/orders`, `POST /seller/shop-orders/{id}/advance` | Shop-scoped order fulfillment |
| Admin | `/admin/seller-applications`, `/admin/products/pending`, `/admin/products/{id}/moderate` | Approve shops/products |
| Admin | `/admin/categories`, `/admin/brands`, `/admin/dashboard`, `/admin/users/{id}/status`, `/admin/shops/{id}/status`, `/admin/audit-logs` | Platform operations |

**Typical happy path:** register a Seller and Customer; first Admin logs in and creates a category; Seller submits an application; Admin approves it; Seller creates a product and a SKU; Seller submits for moderation; Admin approves; Customer saves address, adds SKU to cart, checks out with COD; Seller advances PENDING→CONFIRMED→PROCESSING→SHIPPED; Customer marks received; Customer reviews.

## Database and transaction policy

- Alembic owns schema changes. `0001_initial.py` establishes the migration baseline; `0002_seller_application_fields.py` upgrades older seller-application schemas by preserving the existing `user_id` data under `applicant_id` and filling new business types with `individual`. Existing databases with a valid `alembic_version` at `0001` run `python -m alembic upgrade head`. Never create DB tables at application startup.
- Bootstrap-created databases have no Alembic history and may not match revision `0001`. Do **not** run `alembic stamp 0001` or `upgrade head` against them without first taking a backup and reconciling the full schema against `0001`; the `0002` migration is not a general bootstrap-schema adoption migration. `CREATE TABLE IF NOT EXISTS` does not upgrade existing databases. For manual adoption, verify every baseline table/index/constraint, make schema-compatible changes, then stamp the verified baseline and upgrade; if uncertain, use a schema dump and a separately validated migration plan. PostgreSQL upgrade tests remain necessary before production.
- SQLAlchemy 2.x is intentionally **synchronous** in this version: FastAPI executes `def` route handlers in the threadpool. This is valid for modest traffic; services can later be converted to AsyncSession/psycopg async if beneficial.
- `inventory.quantity_reserved` locks items on checkout; shipment consumes reserved stock; customer cancellation releases reservation. PostgreSQL `SELECT ... FOR UPDATE` protects concurrent checkouts. SQLite tests do **not** verify PostgreSQL locking behavior.
- All monetary amounts are `NUMERIC(18,2)`/`Decimal`. This first pass uses item subtotal only: **shipping fee, voucher discounts, tax and commission are not yet calculated**.
- COD payments remain `PENDING` after delivery until there is a verified cash/settlement workflow. No fake payment success.
- `orders` is customer-owned and can contain multiple `shop_orders`, one per seller. Product name/price/SKU are snapshotted on `order_items`.
- Owners and current shop members are authorized per shop. Granular employee permissions are a planned enhancement.

## Tests

```bash
pytest -q
```

Tests use SQLite in-memory (built-in driver) for quick API behavior checks. Before production, additionally run concurrent inventory/order integration tests against PostgreSQL. The production dependency `psycopg[binary]` is installed from `pyproject.toml`.

## Not implemented in v0.1 (intentional backlog)

- Google OAuth, phone OTP, verified email delivery, forgot/reset password, refresh/revocation tokens, 2FA; login attempt rate limiting.
- Full multi-role shop staff RBAC, shop reports, KYC document upload, bank account verification, seller violation/appeal flows.
- Media upload/S3/MinIO APIs, category attribute dictionaries, SEO media pipelines, flash sales, vouchers, loyalty points, price sorting/filtering, search history, product similarity/recommendations.
- Guest persisted cart, user account deletion and data export, payment providers (MoMo/VNPay/bank), trusted webhook signature checks, shipping provider API, shipping charges, taxes, invoices, COD collection reconciliation.
- Returns/refunds/complaint resolution, images for reviews, live chat, real push/email notification, advanced content moderation, report/analytics, audit log emission from every sensitive operation (currently records seller approvals, product moderation, account/shop status changes).
- Production observability, infrastructure hardening, deadlock retry/serialization strategy, idempotent checkout key, transactional outbox, integration/load/security test suites.

These are **not stubbed as successful actions**. Implement each as a coherent module plus migration and tests.

## Skill references

Read and selectively apply the following skills on [skills.sh](https://skills.sh), after reviewing third-party source and security impact:

- Official FastAPI: https://www.skills.sh/fastapi/fastapi/fastapi
- Backend template: https://www.skills.sh/rebyteai-template/rebyte-skills/fastapi-backend-template
- Supabase PostgreSQL patterns: https://www.skills.sh/supabase/agent-skills/supabase-postgres-best-practices

`docs/architecture.md` explains module boundaries and transaction invariants. `AGENTS.md` contains optional install commands for Codex/Claude skills. The application does not execute any skill code at runtime.
