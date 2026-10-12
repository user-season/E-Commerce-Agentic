from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool

from .config import settings


_pool: ThreadedConnectionPool | None = None


def init_pool() -> None:
    global _pool
    if _pool is not None:
        return

    _pool = ThreadedConnectionPool(
        settings.database_pool_min,
        settings.database_pool_max,
        host=settings.database_host,
        port=settings.database_port,
        dbname=settings.database_name,
        user=settings.database_user,
        password=settings.database_password,
        connect_timeout=5,
    )


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.closeall()
        _pool = None


@contextmanager
def transaction() -> Iterator[RealDictCursor]:
    if _pool is None:
        raise RuntimeError("Database pool has not been initialized")

    connection = _pool.getconn()
    try:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            yield cursor
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        _pool.putconn(connection)


def install_schema() -> None:
    schema_path = Path(settings.schema_path)
    if not schema_path.exists():
        schema_path = Path(__file__).resolve().parents[2] / "database" / "02-commerce.sql"
    if not schema_path.exists():
        return

    schema_sql = schema_path.read_text(encoding="utf-8")
    with transaction() as cursor:
        cursor.execute(schema_sql)
