"""Idempotency for device-submitted items.

Every offline-capable write carries a device-generated `client_id` (UUID). The first successful
request stores a SyncReceipt; a repeated request with the same client_id returns the stored
outcome instead of creating a duplicate. Services call `existing_receipt` first and
`accept`/`reject` at the end of their transaction.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.sync import SyncReceipt


def existing_receipt(session: Session, client_id: uuid.UUID) -> SyncReceipt | None:
    return session.scalar(select(SyncReceipt).where(SyncReceipt.client_id == client_id))


def accept(session: Session, user_id, client_id: uuid.UUID, item_type: str, server_id) -> None:
    session.add(
        SyncReceipt(
            client_id=client_id, user_id=user_id, item_type=item_type, status="accepted",
            server_id=str(server_id),
        )
    )


def reject(session: Session, user_id, client_id: uuid.UUID, item_type: str, error: dict) -> None:
    """Record a rejection in its own transaction so the outcome survives the caller's rollback."""
    session.rollback()
    if existing_receipt(session, client_id) is None:
        session.add(
            SyncReceipt(client_id=client_id, user_id=user_id, item_type=item_type,
                        status="rejected", error=error)
        )
        session.commit()
