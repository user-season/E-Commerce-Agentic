from pathlib import Path

from db import get_connection


if __name__ == "__main__":
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(82735002)")
            cursor.execute(Path("/migration.sql").read_text(encoding="utf-8"))
    print("MLOps prediction lineage migration applied")
