"""Audit log reading (writing is app.core.audit, called by every service)."""

import uuid

from sqlalchemy.orm import Session

from app.core.errors import Forbidden
from app.core.pagination import encode_cursor
from app.modules.audit import domain
from app.modules.audit.repository import AuditRepository
from app.modules.identity.domain import Actor


class AuditService:
    def __init__(self, session: Session):
        self.repo = AuditRepository(session)

    def list(self, actor: Actor, actor_id: uuid.UUID | None, action: str | None, target_type: str | None,
             target_id: str | None, cursor, limit) -> dict:
        if not domain.may_read_audit(actor):
            raise Forbidden("Only superroot can read the audit log")
        rows, lim = self.repo.list(actor_id, action, target_type, target_id, cursor, limit)
        more = len(rows) > lim
        rows = rows[:lim]
        items = [{"id": e.id, "actor": {"id": e.actor_id, "full_name": name} if e.actor_id else None,
                  "action": e.action, "target_type": e.target_type, "target_id": e.target_id,
                  "via": e.via, "data": e.data or {}, "created_at": e.created_at} for e, name in rows]
        nxt = encode_cursor(rows[-1][0].created_at, rows[-1][0].id) if more and rows else None
        return {"items": items, "next_cursor": nxt}
