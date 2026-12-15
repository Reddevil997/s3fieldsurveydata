import uuid
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.pagination import paginate
from app.models.sync import SyncReceipt


class SyncRepository:
    def __init__(self, session: Session):
        self.s = session

    def by_client_id(self, client_id: uuid.UUID) -> SyncReceipt | None:
        return self.s.scalar(select(SyncReceipt).where(SyncReceipt.client_id == client_id))

    def delete(self, client_id: uuid.UUID) -> None:
        self.s.execute(delete(SyncReceipt).where(SyncReceipt.client_id == client_id))

    def list_for_user(self, user_id: uuid.UUID, status: str | None, cursor, limit):
        stmt = select(SyncReceipt).where(SyncReceipt.user_id == user_id)
        if status:
            stmt = stmt.where(SyncReceipt.status == status)
        stmt, lim = paginate(stmt, SyncReceipt.created_at, SyncReceipt.id, cursor, limit)
        return list(self.s.scalars(stmt)), lim

    def for_client_ids(self, user_id: uuid.UUID, client_ids: list[uuid.UUID]) -> list[SyncReceipt]:
        if not client_ids:
            return []
        return list(self.s.scalars(
            select(SyncReceipt).where(SyncReceipt.user_id == user_id,
                                      SyncReceipt.client_id.in_(client_ids))
        ))

    def count_rejected(self, since: datetime | None = None) -> int:
        stmt = select(func.count()).select_from(SyncReceipt).where(SyncReceipt.status == "rejected")
        if since:
            stmt = stmt.where(SyncReceipt.created_at >= since)
        return self.s.scalar(stmt) or 0
