from typing import Literal

from fastapi import APIRouter

from app.core.deps import ActorDep, SessionDep
from app.core.pagination import Page
from app.modules.sync import schemas as s
from app.modules.sync.service import SyncService

router = APIRouter(tags=["sync"])


@router.get("/sync/receipts", response_model=Page[s.ReceiptOut])
def receipts(actor: ActorDep, session: SessionDep,
             status: Literal["accepted", "rejected"] | None = None,
             cursor: str | None = None, limit: int = 50):
    return SyncService(session).receipts(actor, status, cursor, limit)


@router.post("/sync/status", response_model=list[s.StatusItem])
def sync_status(body: s.StatusRequest, actor: ActorDep, session: SessionDep):
    return SyncService(session).status(actor, body.client_ids)
