"""Upgrade populated legacy orders without breaking referencing rows or retries."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError


def test_upgrade_preserves_old_orders_and_enforces_scoped_retry_key():
    path = Path(__file__).resolve().parents[1] / 'alembic/versions/0004_checkout_safety.py'
    spec = spec_from_file_location('checkout_safety_migration', path)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = create_engine('sqlite+pysqlite://')
    with engine.begin() as connection:
        connection.execute(text('PRAGMA foreign_keys=ON'))
        connection.execute(text('CREATE TABLE orders (id CHAR(32) PRIMARY KEY, user_id CHAR(32) NOT NULL, total_amount NUMERIC(18,2) NOT NULL)'))
        connection.execute(text('CREATE TABLE payments (id CHAR(32) PRIMARY KEY, order_id CHAR(32) REFERENCES orders(id))'))
        connection.execute(text("INSERT INTO orders VALUES ('old-1', 'buyer-1', 25.00), ('old-2', 'buyer-1', 30.00)"))
        connection.execute(text("INSERT INTO payments VALUES ('payment-1', 'old-1')"))
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
        rows = connection.execute(text('SELECT id, total_amount, shipping_amount, shipping_policy, idempotency_key FROM orders ORDER BY id')).all()
        assert [tuple(row) for row in rows] == [('old-1', 25, 0, 'LEGACY_UNSPECIFIED', None), ('old-2', 30, 0, 'LEGACY_UNSPECIFIED', None)]
        assert connection.execute(text('PRAGMA foreign_key_check')).all() == []
        assert connection.execute(text('SELECT order_id FROM payments')).scalar() == 'old-1'
        assert any(index['name'] == 'uq_orders_user_checkout_key' and index['unique'] for index in inspect(connection).get_indexes('orders'))
        connection.execute(text("INSERT INTO orders (id,user_id,total_amount,idempotency_key) VALUES ('new-1','buyer-1',25,'key-1')"))
        assert connection.execute(text("SELECT shipping_policy FROM orders WHERE id='new-1'")).scalar() == 'FREE_SHIPPING'
        with pytest.raises(IntegrityError):
            with connection.begin_nested():
                connection.execute(text("INSERT INTO orders (id,user_id,total_amount,idempotency_key) VALUES ('duplicate','buyer-1',25,'key-1')"))
        connection.execute(text("INSERT INTO orders (id,user_id,total_amount,idempotency_key) VALUES ('other-user','buyer-2',25,'key-1')"))
    engine.dispose()
