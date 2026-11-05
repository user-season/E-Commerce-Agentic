# Database migrations

Alembic is the schema source of truth for installations created with Alembic. Back up the database, then run `python -m alembic upgrade head`. Revision `0002` preserves seller applications while adding missing model fields and check constraints. If `business_type` must be backfilled, legacy rows are assigned `individual`.

`init-db/01-init.sql` is for a fresh database. Its `CREATE TABLE IF NOT EXISTS` statements do not upgrade an existing schema. The SQL file at `migrations/0002_seller_applications.sql` is an alternative for seller-application-only legacy upgrades where the remaining database schema is already compatible with the current application; it conditionally renames `user_id`, adds/backfills `business_type`, and adds review fields, constraints and indexes. It does not reconcile unrelated catalog, inventory, cart or order schema drift. Do not apply both migration paths to the same database.

## Existing raw-bootstrap databases without Alembic tracking

Do **not** run `alembic upgrade head` directly against a populated database with no `alembic_version`: Alembic will attempt the baseline `0001` and try to recreate existing tables. First take a verified backup, compare the complete live schema with `alembic/versions/0001_initial.py` (not only `seller_applications`), and reconcile any differences. Only when the entire database is confirmed equivalent to revision `0001` may an operator baseline it with `python -m alembic stamp 0001`, then run `python -m alembic upgrade head`. If it is not equivalent, migrate/reconcile it in a staging copy first; do not stamp or run `0001` blindly. For the legacy SQL-only route, inspect and back up the database, then apply the numbered SQL migration once with `psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f migrations/0002_seller_applications.sql`.

No PostgreSQL upgrade was executed as part of this change; test the chosen procedure against a disposable staging copy before production.
