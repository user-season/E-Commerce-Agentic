from uuid import UUID
from sqlalchemy.orm import Session
from app.modules.admin.models import AuditLog
from app.modules.users.user_models import User


def audit(db: Session, actor: User, action: str, entity_type: str,
          entity_id: UUID, detail: dict | None = None) -> None:
    """Part of the caller transaction; never commits on its own."""
    db.add(AuditLog(actor_id=actor.id, action=action, entity_type=entity_type,
                    entity_id=entity_id, detail=detail or {}))
