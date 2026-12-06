"""Apply only messaging revision 0003 to an untracked raw-bootstrap database.

Inspection is the default. Schema changes require --apply; no baseline is stamped.
Alembic-managed databases must use the normal Alembic upgrade path instead.
"""
import argparse
from pathlib import Path

from alembic.config import Config
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, create_engine, inspect

from app.core.config import get_settings

MESSAGING_TABLES = ("shop_conversations", "shop_messages")
REQUIRED_COLUMNS = {
    "shop_conversations": {"id", "shop_id", "customer_id", "created_at", "updated_at"},
    "shop_messages": {"id", "conversation_id", "sender_id", "body", "created_at"},
}


def inspect_messaging_schema(connection: Connection) -> bool:
    """Return True for existing messaging tables; refuse ambiguous schema states."""
    inspector = inspect(connection)
    if inspector.has_table("alembic_version"):
        raise RuntimeError("Database has Alembic tracking. Inspect its revision and use alembic upgrade head.")
    for table in ("users", "shops"):
        if not inspector.has_table(table) or "id" not in {
            column["name"] for column in inspector.get_columns(table)
        }:
            raise RuntimeError(f"Missing prerequisite {table}.id; reconcile the database first.")
    existing = [table for table in MESSAGING_TABLES if inspector.has_table(table)]
    if existing and len(existing) != len(MESSAGING_TABLES):
        raise RuntimeError("Messaging schema is partially present; reconcile it before applying this migration.")
    for table in existing:
        missing = REQUIRED_COLUMNS[table] - {
            column["name"] for column in inspector.get_columns(table)
        }
        if missing:
            raise RuntimeError(f"Incompatible {table}: missing columns {sorted(missing)}.")
    return bool(existing)


def migrate_shop_messaging(connection: Connection) -> bool:
    """Reuse revision 0003 without replaying or stamping unrelated migrations.

    The caller owns the transaction. Returns False when no tables need creating.
    """
    if inspect_messaging_schema(connection):
        return False
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
    revision = ScriptDirectory.from_config(config).get_revision("0003")
    with Operations.context(MigrationContext.configure(connection)):
        revision.module.upgrade()
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Create messaging tables after backing up the database")
    args = parser.parse_args()
    settings = get_settings()
    engine = create_engine(settings.DATABASE_URL)
    try:
        with engine.begin() as connection:
            if connection.dialect.name != "postgresql":
                raise RuntimeError("This operator command targets PostgreSQL databases only.")
            # Prevent simultaneous executions of this repair command.
            from sqlalchemy import text
            connection.execute(text("SELECT pg_advisory_xact_lock(730003)"))
            exists = inspect_messaging_schema(connection)
            if exists:
                print("Messaging tables already exist. No schema or data changed.")
            elif args.apply:
                migrate_shop_messaging(connection)
                print("Created shop_conversations and shop_messages using revision 0003.")
                print("Existing data and Alembic tracking were not changed.")
            else:
                print("Untracked bootstrap database: both messaging tables are missing.")
                print("Back up the database, then run: python -m scripts.migrate_shop_messaging --apply")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
