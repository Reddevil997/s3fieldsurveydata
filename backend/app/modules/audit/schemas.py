import uuid
from datetime import datetime

from pydantic import BaseModel


class ActorRef(BaseModel):
    id: uuid.UUID
    full_name: str | None


class AuditEntryOut(BaseModel):
    id: uuid.UUID
    actor: ActorRef | None
    action: str
    target_type: str
    target_id: str | None
    via: str
    data: dict
    created_at: datetime
