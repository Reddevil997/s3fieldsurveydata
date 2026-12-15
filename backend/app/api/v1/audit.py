import uuid

from fastapi import APIRouter

from app.core.deps import ActorDep, SessionDep
from app.core.pagination import Page
from app.modules.audit import schemas as s
from app.modules.audit.service import AuditService

router = APIRouter(tags=["audit"])


@router.get("/audit", response_model=Page[s.AuditEntryOut])
def audit_log(actor: ActorDep, session: SessionDep, actor_id: uuid.UUID | None = None,
              action: str | None = None, target_type: str | None = None, target_id: str | None = None,
              cursor: str | None = None, limit: int = 50):
    return AuditService(session).list(actor, actor_id, action, target_type, target_id, cursor, limit)
