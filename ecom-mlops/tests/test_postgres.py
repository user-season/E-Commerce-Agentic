from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from recommender.domain import Dataset, Interaction, Product
from recommender.infrastructure import postgres


def test_queries_enforce_product_eligibility_and_deduplicate_products():
    sql = " ".join(postgres._PRODUCTS_SQL.text.lower().split())
    assert "select distinct p.id::text" in sql
    assert "p.status = 'approved'" in sql
    assert "c.is_active is true" in sql
    assert "s.status = 'active'" in sql
    assert "s.is_on_vacation is false" in sql
    assert "v.is_active is true" in sql
    assert "i.quantity_on_hand > i.quantity_reserved" in sql
    assert "exists (" in sql


def test_purchase_timestamp_prefers_delivery_history_and_only_reads_delivered_orders():
    sql = " ".join(postgres._INTERACTIONS_SQL.text.lower().split())
    assert "where so.status = 'delivered'" in sql
    assert "h.new_status = 'delivered'" in sql
    assert "coalesce(delivered.changed_at, so.updated_at)" in sql
    assert "o.user_id::text" in sql
    assert "w.user_id::text" in sql
    assert "w.created_at >= :cutoff" in sql


def test_extract_dataset_runs_read_only_consistent_snapshot_and_disposes_engine(monkeypatch):
    captured = datetime(2025, 1, 1, tzinfo=UTC)
    calls = []
    product_row = {
        "product_id": "prod-1",
        "name": "Lamp",
        "description": "Light",
        "category": "Home",
        "brand": "Acme",
    }
    interaction_row = {
        "user_id": "user-1",
        "product_id": "prod-1",
        "occurred_at": captured,
        "weight": 1.0,
    }

    class Result:
        def __init__(self, rows=(), scalar=None):
            self._rows, self._scalar = rows, scalar

        def mappings(self):
            return self

        def all(self):
            return self._rows

        def scalar_one(self):
            return self._scalar

    class Connection:
        def __enter__(self):
            calls.append(("enter",))
            return self

        def __exit__(self, *args):
            calls.append(("exit",))

        def exec_driver_sql(self, sql):
            calls.append(("driver", sql))

        def execute(self, statement, params=None):
            calls.append(("execute", statement, params))
            if str(statement).strip().lower().startswith("select transaction_timestamp"):
                return Result(scalar=captured)
            if statement is postgres._PRODUCTS_SQL:
                return Result(rows=[product_row])
            if statement is postgres._INTERACTIONS_SQL:
                assert params == {"cutoff": captured - timedelta(days=30)}
                return Result(rows=[interaction_row])
            raise AssertionError(f"Unexpected SQL: {statement}")

    class Engine:
        def connect(self):
            return Connection()

        def dispose(self):
            calls.append(("dispose",))

    monkeypatch.setattr(
        postgres, "create_engine", lambda url: calls.append(("engine", url)) or Engine()
    )
    dataset = postgres.extract_dataset("postgresql://readonly/db", lookback_days=30)

    assert dataset == Dataset(
        products=(Product("prod-1", "Lamp", "Light", "Home", "Acme"),),
        interactions=(Interaction("user-1", "prod-1", captured, 1.0),),
        captured_at=captured,
    )
    assert calls[0] == ("engine", "postgresql://readonly/db")
    assert calls[1] == ("enter",)
    assert calls[2] == ("driver", "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
    assert calls[3] == ("driver", "SET LOCAL statement_timeout = '30s'")
    assert calls[-2:] == [("exit",), ("dispose",)]


def test_extract_dataset_disposes_engine_on_failure(monkeypatch):
    class BrokenEngine:
        def connect(self):
            raise RuntimeError("connection failed")

        def dispose(self):
            disposed.append(True)

    disposed = []
    monkeypatch.setattr(postgres, "create_engine", lambda _: BrokenEngine())
    with pytest.raises(RuntimeError, match="connection failed"):
        postgres.extract_dataset("postgresql://readonly/db")
    assert disposed == [True]


@pytest.mark.parametrize("value", [0, -1, 1.5, True, "30"])
def test_extract_dataset_rejects_invalid_lookback(value):
    with pytest.raises(ValueError, match="lookback_days"):
        postgres.extract_dataset("unused", lookback_days=value)
