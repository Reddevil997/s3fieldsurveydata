"""Sync receipts: idempotent processing of device submissions and the receipts API."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import idempotency
from app.core.errors import AppError, Conflict, ValidationFailed
from app.core.pagination import build_page
from app.models.sync import SyncReceipt
from app.modules.identity.domain import Actor
from app.modules.sync import domain
from app.modules.sync.domain import Replay
from app.modules.sync.repository import SyncRepository


def receipt_out(r: SyncReceipt) -> dict:
    return {"client_id": r.client_id, "item_type": r.item_type, "status": r.status,
            "server_id": r.server_id, "error": r.error, "created_at": r.created_at}


def run_idempotent(session: Session, actor: Actor, client_id: uuid.UUID, item_type: str,
                   load_stored: Callable[[str], Any], process: Callable[[], tuple[Any, Any]]
                   ) -> tuple[Any, bool]:
    """Process a device submission exactly once.

    `process()` performs the use case inside the open transaction (without committing) and returns
    (result, server_id). `load_stored(server_id)` rebuilds the result of an earlier success.
    Returns (result, created). Business errors are recorded as a rejected receipt, then re-raised.
    """
    repo = SyncRepository(session)
    for attempt in range(2):
        receipt = repo.by_client_id(client_id)
        decision = domain.replay_decision(
            receipt.user_id if receipt else None, receipt.item_type if receipt else None,
            receipt.status if receipt else None, actor.user_id, item_type)
        if decision == Replay.FOREIGN:
            raise Conflict("client_id was already used for another item",
                           [{"field": "client_id", "issue": "already used"}])
        if decision == Replay.RETURN_STORED:
            return load_stored(receipt.server_id), False
        if decision == Replay.RETRY:
            repo.delete(client_id)
        try:
            result, server_id = process()
            idempotency.accept(session, actor.user_id, client_id, item_type, server_id)
            session.commit()
            return result, True
        except IntegrityError:
            # A concurrent request with the same client_id won the race: answer with its outcome.
            session.rollback()
            if attempt == 1:
                raise
        except AppError as exc:
            _record_rejection(session, actor, client_id, item_type, exc)
            raise
    raise Conflict("Concurrent submission")  # pragma: no cover


def _record_rejection(session: Session, actor: Actor, client_id: uuid.UUID, item_type: str,
                      exc: AppError) -> None:
    error = domain.error_payload(exc.code, exc.message, exc.details)
    session.rollback()
    existing = SyncRepository(session).by_client_id(client_id)
    if existing is not None and existing.status == "rejected" and existing.user_id == actor.user_id:
        existing.error = error
        existing.created_at = datetime.now(UTC)
        session.commit()
        return
    idempotency.reject(session, actor.user_id, client_id, item_type, error)


class SyncService:
    def __init__(self, session: Session):
        self.s = session
        self.repo = SyncRepository(session)

    def receipts(self, actor: Actor, status: str | None, cursor, limit) -> dict:
        rows, lim = self.repo.list_for_user(actor.user_id, status, cursor, limit)
        return build_page(rows, lim, receipt_out)

    def status(self, actor: Actor, client_ids: list[uuid.UUID]) -> list[dict]:
        if len(client_ids) > domain.MAX_STATUS_IDS:
            raise ValidationFailed("Too many client_ids",
                                   [{"field": "client_ids", "issue": f"at most {domain.MAX_STATUS_IDS}"}])
        found = {r.client_id: r for r in self.repo.for_client_ids(actor.user_id, client_ids)}
        out = []
        for cid in dict.fromkeys(client_ids):
            r = found.get(cid)
            out.append({"client_id": cid, "status": r.status if r else "unknown",
                        "server_id": r.server_id if r else None, "error": r.error if r else None})
        return out
