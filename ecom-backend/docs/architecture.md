# Architecture notes — NAOH API v0.1

## Business boundaries

- `auth`: Password account registration, short-lived bearer JWT, DB-backed `httpOnly` refresh sessions (`/auth/refresh`, `/auth/logout`), and password changes (`/auth/change-password`). Identity is `users`. Only Admin provisioning script can assign the global ADMIN role.
- `users`: Contact/shipping addresses, product wishlist, followed shops.
- `sellers`: Shop applications reviewed by Admin, public shop search, shop analytics KPIs, and REST customer–shop messaging (`shop_conversations`, `shop_messages`). Shop owner/active members can access that shop; only owners can edit shop or invite staff.
- `catalog`: Products, variants, images and review state. Public queries show approved products from active, non-vacation shops only, supporting search, price/rating/brand/attribute/stock filters and sorting. Changes to approved products intentionally require a future product-revision workflow; there is no silent bypass of moderation.
- `inventory`: One stock balance per variant plus low-stock queries (`/seller/inventory/shops/{shop_id}/low-stock`). Reserved count is reduced either on shipment (physical stock also decremented) or cancellation (reserved released). Maintain nonnegative invariants.
- `carts`: Registered-user persistent cart. Validation of product availability repeats at checkout, and monetary values always come from database, never React request values.
- `orders`: Customer order is split into per-shop orders and immutable purchase-line snapshots. Supports both cart checkout and direct buy-now checkout with `/checkout/quote`, `quote_token`, and `idempotency_key` deduplication. Checkout locks stock rows with `FOR UPDATE` (Postgres) in ascending variant UUID order.
- `payments`: COD pending record only. Online payment service isn't provided and must never be marked successful without verified gateway confirmation.
- `shipping`: Shipment exists when seller advances to SHIPPED; external carrier integrations not implemented.
- `reviews`: One review per purchased order item, only following DELIVERED status, plus seller review listing and replies.
- `notifications`: In-app user notifications with pagination, read-state updates, mark-all-read and deletion.
- `assistant`: PostgreSQL persistence for `ecom-agent` conversations (`customer`/`seller` modes), structured `ConversationState`, and turn telemetry (protected by user JWT + `X-Agent-API-Key` for agent writes).
- `recommendation`: Admin dataset extraction, training job orchestration, model registry/activation proxy to `ecom-recommendation`, and customer/item recommendation serving with live eligibility filtering and popularity fallback.
- `admin`: Moderation, account/shop controls, detail views, AI Assistant analytics (`/admin/ai/overview`, `/admin/ai/turns`), and filtered audit logs with CSV export.

## New module recipe

1. Create `modules/<feature>/models.py` and import its tables in `db/models.py`.
2. Add Pydantic input/output models in `schemas.py` with strict validation.
3. Add data access helpers to `repository.py`. Keep query filtering/scoping close to the repository.
4. Put state transitions and single-transaction workflows into `service.py`.
5. Keep `router.py` for auth dependency, HTTP contract, response translation.
6. Wire the router in `api/router.py`.
7. Create an Alembic revision and inspect generated SQL/indexes/foreign keys.
8. Add positive, cross-user negative, shop-isolation, and transactional tests.

## Known production gaps

- Current `get_db` yields a **sync** Session and route handlers are `def` to run in FastAPI's worker threadpool; SQLAlchemy `AsyncSession` is a separate future refactor, not an implied implementation.
- Inventory lock semantics in SQLite do not validate concurrent checkout correctness. Add PostgreSQL integration tests with two simultaneous transactions before release.
- Online payment gateway callbacks (idempotent event IDs and verified provider signatures) are not implemented; checkout currently supports COD only.
- Centralize exception mapping and add rate limiting, structured logging, correlation IDs, metrics, and failure monitoring.
- Introduce dynamic RBAC permissions scoped by shop; current implementation uses OWNER/active-member access for seller operations.
