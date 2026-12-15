"""Sync receipts for offline-capable writes (wraps app.core.idempotency).

A rejection is recorded so `/v1/sync/receipts` can show it; if the device later retries the same
client_id successfully (e.g. the parent survey has synced meanwhile), the stale rejection is
replaced by the acceptance.
"""

import uuid
from collections.abc import Callable

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core import idempotency
from app.core.errors import AppError
from app.models import SyncReceipt


def accept(session: Session, user_id, client_id: uuid.UUID, item_type: str, server_id) -> None:
    session.execute(delete(SyncReceipt).where(SyncReceipt.client_id == client_id,
                                              SyncReceipt.status == "rejected"))
    idempotency.accept(session, user_id, client_id, item_type, server_id)


def with_rejection_receipt[T](session: Session, user_id, client_id: uuid.UUID, item_type: str,
                            fn: Callable[[], T]) -> T:
    """Run fn; on a business error record a rejected receipt (own transaction) and re-raise."""
    try:
        return fn()
    except AppError as exc:
        idempotency.reject(session, user_id, client_id, item_type,
                           {"code": exc.code, "message": exc.message, "details": exc.details})
        raise
