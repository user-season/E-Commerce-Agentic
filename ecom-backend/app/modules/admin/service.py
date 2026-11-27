import threading
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.admin.models import AuditLog
from app.modules.users.user_models import User

_audit_ts_lock = threading.Lock()
_last_audit_ts: datetime | None = None


def _next_audit_timestamp() -> datetime:
    global _last_audit_ts
    now = datetime.now(UTC)
    with _audit_ts_lock:
        if _last_audit_ts is not None and now <= _last_audit_ts:
            now = _last_audit_ts + timedelta(microseconds=1)
        _last_audit_ts = now
    return now


def audit(db: Session, actor: User, action: str, entity_type: str,
          entity_id: UUID, detail: dict | None = None) -> None:
    """Part of the caller transaction; never commits on its own."""
    db.add(
        AuditLog(
            actor_id=actor.id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            detail=detail or {},
            created_at=_next_audit_timestamp(),
        )
    )
