"""Regression coverage for upgrading a legacy seller application table on SQLite."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError


MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "0002_seller_application_fields.py"
)


def test_upgrade_legacy_seller_applications_on_sqlite():
    spec = spec_from_file_location("seller_application_migration_0002", MIGRATION_PATH)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)

    engine = create_engine("sqlite+pysqlite://")
    with engine.begin() as connection:
        connection.execute(text("PRAGMA foreign_keys=ON"))
        connection.execute(
            text("CREATE TABLE users (id CHAR(32) PRIMARY KEY, email VARCHAR(255) NOT NULL)")
        )
        connection.execute(
            text(
                """CREATE TABLE seller_applications (
                    id CHAR(32) PRIMARY KEY,
                    user_id CHAR(32) NOT NULL,
                    shop_name VARCHAR(200) NOT NULL,
                    slug VARCHAR(220) NOT NULL,
                    business_type VARCHAR(20) NULL,
                    status VARCHAR(20) NOT NULL,
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL,
                    FOREIGN KEY(user_id) REFERENCES users(id)
                )"""
            )
        )
        connection.execute(
            text("INSERT INTO users (id, email) VALUES ('user-1', 'legacy@example.test')")
        )
        connection.execute(
            text(
                """INSERT INTO seller_applications
                   (id, user_id, shop_name, slug, business_type, status, created_at, updated_at)
                   VALUES ('application-1', 'user-1', 'Legacy Shop', 'legacy-shop', NULL,
                           'pending', '2024-01-01', '2024-01-01')"""
            )
        )

        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

        row = connection.execute(
            text(
                "SELECT id, applicant_id, shop_name, business_type, status "
                "FROM seller_applications WHERE id = 'application-1'"
            )
        ).one()
        assert tuple(row) == (
            "application-1",
            "user-1",
            "Legacy Shop",
            "individual",
            "pending",
        )

        columns = {column["name"]: column for column in inspect(connection).get_columns("seller_applications")}
        assert "user_id" not in columns
        assert columns["applicant_id"]["nullable"] is False
        assert columns["business_type"]["nullable"] is False
        assert {"reviewed_by", "rejection_reason", "reviewed_at"} <= columns.keys()
        foreign_keys = inspect(connection).get_foreign_keys("seller_applications")
        assert any(fk["constrained_columns"] == ["applicant_id"] for fk in foreign_keys)
        assert any(fk["constrained_columns"] == ["reviewed_by"] for fk in foreign_keys)
        check_constraints = inspect(connection).get_check_constraints("seller_applications")
        check_sql = {constraint["sqltext"] for constraint in check_constraints}
        assert any(
            "status IN ('pending', 'approved', 'rejected')" in condition
            for condition in check_sql
        )
        assert any(
            "business_type IN ('individual', 'company')" in condition
            for condition in check_sql
        )

        invalid_rows = (
            ("invalid-status", "not-a-valid-status", "individual"),
            ("invalid-business-type", "pending", "partnership"),
        )
        for application_id, status, business_type in invalid_rows:
            with pytest.raises(IntegrityError):
                with connection.begin_nested():
                    connection.execute(
                        text(
                            """INSERT INTO seller_applications
                               (id, applicant_id, shop_name, slug, business_type, status,
                                created_at, updated_at)
                               VALUES (:id, 'user-1', 'Invalid Shop', :slug, :business_type,
                                       :status, '2024-01-01', '2024-01-01')"""
                        ),
                        {
                            "id": application_id,
                            "slug": application_id,
                            "business_type": business_type,
                            "status": status,
                        },
                    )

        assert {index["name"] for index in inspect(connection).get_indexes("seller_applications")} >= {
            "ix_seller_applications_applicant_id",
            "ix_seller_applications_reviewed_by",
        }
    engine.dispose()


def test_upgrade_adds_missing_applicant_foreign_key_on_sqlite():
    spec = spec_from_file_location("seller_application_migration_0002_fk", MIGRATION_PATH)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)

    engine = create_engine("sqlite+pysqlite://")
    with engine.begin() as connection:
        connection.execute(text("PRAGMA foreign_keys=ON"))
        connection.execute(
            text("CREATE TABLE users (id CHAR(32) PRIMARY KEY, email VARCHAR(255) NOT NULL)")
        )
        connection.execute(
            text(
                """CREATE TABLE seller_applications (
                    id CHAR(32) PRIMARY KEY,
                    applicant_id CHAR(32) NOT NULL,
                    shop_name VARCHAR(200) NOT NULL,
                    slug VARCHAR(220) NOT NULL,
                    business_type VARCHAR(20) NOT NULL,
                    status VARCHAR(20) NOT NULL,
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL
                )"""
            )
        )
        connection.execute(
            text("INSERT INTO users (id, email) VALUES ('user-1', 'applicant@example.test')")
        )
        connection.execute(
            text(
                """INSERT INTO seller_applications
                   (id, applicant_id, shop_name, slug, business_type, status, created_at, updated_at)
                   VALUES ('application-1', 'user-1', 'Applicant Shop', 'applicant-shop',
                           'individual', 'pending', '2024-01-01', '2024-01-01')"""
            )
        )

        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

        foreign_keys = inspect(connection).get_foreign_keys("seller_applications")
        assert any(
            fk["constrained_columns"] == ["applicant_id"]
            and fk["referred_table"] == "users"
            and fk["referred_columns"] == ["id"]
            for fk in foreign_keys
        )
    engine.dispose()
