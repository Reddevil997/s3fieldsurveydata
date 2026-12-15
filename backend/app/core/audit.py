"""Audit trail. Called by application services inside their transaction."""

from sqlalchemy.orm import Session

from app.models.audit import AuditLog


def record(session: Session, actor, action: str, target_type: str, target_id=None, **data) -> None:
    session.add(
        AuditLog(
            actor_id=getattr(actor, "user_id", None),
            action=action,
            target_type=target_type,
            target_id=str(target_id) if target_id is not None else None,
            via=getattr(actor, "via", "system"),
            data={k: (str(v) if not isinstance(v, (int, float, bool, str, type(None), list, dict)) else v) for k, v in data.items()},
        )
    )
