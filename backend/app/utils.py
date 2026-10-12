import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from psycopg2.extras import Json


def slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", ascii_value.lower()).strip("-")


def json_ready(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, dict):
        return {key: json_ready(item) for key, item in value.items()}
    if isinstance(value, list):
        return [json_ready(item) for item in value]
    return value


def audit(cursor, actor_id: int | None, action: str, entity_type: str, entity_id, metadata=None):
    cursor.execute(
        """
        INSERT INTO audit_logs(actor_id, action, entity_type, entity_id, metadata)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (actor_id, action, entity_type, str(entity_id) if entity_id is not None else None, Json(metadata or {})),
    )
