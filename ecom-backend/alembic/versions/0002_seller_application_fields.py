"""Align seller application columns with the current model.

Revision ID: 0002
Revises: 0001
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "seller_applications" not in inspector.get_table_names():
        raise RuntimeError("seller_applications table is missing; reconcile the existing schema before migration")

    columns = {column["name"] for column in inspector.get_columns("seller_applications")}
    if "applicant_id" not in columns and "user_id" in columns:
        op.alter_column("seller_applications", "user_id", new_column_name="applicant_id")
        columns.remove("user_id")
        columns.add("applicant_id")
        # Recreate the inspector: its cached column metadata still reflects
        # the legacy user_id name after the rename.
        inspector = sa.inspect(bind)
        inspector.clear_cache()
    if "applicant_id" not in columns:
        raise RuntimeError("seller_applications must contain applicant_id or legacy user_id")
    if "user_id" in columns:
        raise RuntimeError("seller_applications contains both user_id and applicant_id; reconcile their data before migration")

    applicant_column = next(column for column in inspector.get_columns("seller_applications") if column["name"] == "applicant_id")
    if applicant_column["nullable"]:
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("seller_applications") as batch:
                batch.alter_column("applicant_id", nullable=False)
        else:
            op.alter_column("seller_applications", "applicant_id", nullable=False)
    applicant_fk_exists = any(
        fk.get("constrained_columns") == ["applicant_id"] and fk.get("referred_table") == "users"
        for fk in inspector.get_foreign_keys("seller_applications")
    )
    if not applicant_fk_exists:
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("seller_applications") as batch:
                batch.create_foreign_key("fk_seller_applications_applicant_id_users", "users", ["applicant_id"], ["id"])
        else:
            op.create_foreign_key("fk_seller_applications_applicant_id_users", "seller_applications", "users", ["applicant_id"], ["id"])

    business_type_is_nullable = True
    if "business_type" not in columns:
        op.add_column("seller_applications", sa.Column("business_type", sa.String(20), nullable=True))
        columns.add("business_type")
    else:
        business_type_column = next(
            column for column in inspector.get_columns("seller_applications")
            if column["name"] == "business_type"
        )
        business_type_is_nullable = business_type_column["nullable"]

    # Backfill only missing values; preserve all existing application values.
    op.execute("UPDATE seller_applications SET business_type = 'individual' WHERE business_type IS NULL")
    if business_type_is_nullable:
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("seller_applications") as batch:
                batch.alter_column("business_type", nullable=False)
        else:
            op.alter_column("seller_applications", "business_type", nullable=False)

    if "reviewed_by" not in columns:
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("seller_applications") as batch:
                batch.add_column(sa.Column("reviewed_by", sa.Uuid(), nullable=True))
                batch.create_foreign_key("fk_seller_applications_reviewed_by_users", "users", ["reviewed_by"], ["id"])
        else:
            op.add_column("seller_applications", sa.Column("reviewed_by", sa.Uuid(), nullable=True))
        columns.add("reviewed_by")
    foreign_keys = {fk["name"] for fk in sa.inspect(bind).get_foreign_keys("seller_applications")}
    if "fk_seller_applications_reviewed_by_users" not in foreign_keys and "reviewed_by" in columns:
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("seller_applications") as batch:
                batch.create_foreign_key("fk_seller_applications_reviewed_by_users", "users", ["reviewed_by"], ["id"])
        else:
            op.create_foreign_key("fk_seller_applications_reviewed_by_users", "seller_applications", "users", ["reviewed_by"], ["id"])

    # Add absent constraints after all referenced columns exist. Existing values
    # outside the accepted domain make the migration fail rather than being hidden.
    constraints = {constraint["name"] for constraint in sa.inspect(bind).get_check_constraints("seller_applications")}
    missing_checks = []
    if not any(name in {"ck_seller_applications_status", "ck_seller_applications_ck_seller_applications_status"} for name in constraints):
        missing_checks.append(("ck_seller_applications_status", "status IN ('pending', 'approved', 'rejected')"))
    if not any(name in {"ck_seller_applications_business_type", "ck_seller_applications_ck_seller_applications_business_type"} for name in constraints):
        missing_checks.append(("ck_seller_applications_business_type", "business_type IN ('individual', 'company')"))
    if missing_checks and bind.dialect.name == "sqlite":
        with op.batch_alter_table("seller_applications") as batch:
            for name, condition in missing_checks:
                batch.create_check_constraint(name, condition)
    else:
        for name, condition in missing_checks:
            op.create_check_constraint(name, "seller_applications", condition)
    if "rejection_reason" not in columns:
        op.add_column("seller_applications", sa.Column("rejection_reason", sa.Text(), nullable=True))
    if "reviewed_at" not in columns:
        op.add_column("seller_applications", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))

    indexes = {index["name"] for index in sa.inspect(bind).get_indexes("seller_applications")}
    if "ix_seller_applications_applicant_id" not in indexes:
        op.create_index("ix_seller_applications_applicant_id", "seller_applications", ["applicant_id"])
    if "ix_seller_applications_reviewed_by" not in indexes:
        op.create_index("ix_seller_applications_reviewed_by", "seller_applications", ["reviewed_by"])


def downgrade() -> None:
    # A no-op avoids dropping application/review data on rollback.
    pass
