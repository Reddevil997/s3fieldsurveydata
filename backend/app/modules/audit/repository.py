import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.pagination import paginate
from app.models.audit import AuditLog
from app.models.identity import User


class AuditRepository:
    def __init__(self, session: Session):
        self.s = session

    def list(self, actor_id: uuid.UUID | None, action: str | None, target_type: str | None,
             target_id: str | None, cursor, limit):
        stmt = select(AuditLog, User.full_name).outerjoin(User, User.id == AuditLog.actor_id)
        if actor_id:
            stmt = stmt.where(AuditLog.actor_id == actor_id)
        if action:
            stmt = stmt.where(AuditLog.action.startswith(action))
        if target_type:
            stmt = stmt.where(AuditLog.target_type == target_type)
        if target_id:
            stmt = stmt.where(AuditLog.target_id == target_id)
        stmt, lim = paginate(stmt, AuditLog.created_at, AuditLog.id, cursor, limit)
        return self.s.execute(stmt).all(), lim
