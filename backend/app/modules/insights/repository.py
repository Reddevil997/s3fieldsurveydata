import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Attachment, InsightEntry, InsightRevision, StoredFile, Survey, User


class InsightsRepository:
    def __init__(self, session: Session):
        self.s = session

    def add(self, obj):
        self.s.add(obj)
        self.s.flush()
        return obj

    def survey(self, survey_id: uuid.UUID) -> Survey | None:
        sv = self.s.get(Survey, survey_id)
        return sv if sv and not sv.deleted else None

    def entry(self, entry_id: uuid.UUID, lock: bool = False) -> InsightEntry | None:
        stmt = select(InsightEntry).where(InsightEntry.id == entry_id)
        if lock:
            stmt = stmt.with_for_update()
        return self.s.scalar(stmt)

    def entry_by_client_id(self, client_id: uuid.UUID) -> InsightEntry | None:
        return self.s.scalar(select(InsightEntry).where(InsightEntry.client_id == client_id))

    def entries_of(self, survey_id: uuid.UUID) -> list[InsightEntry]:
        return list(self.s.scalars(select(InsightEntry).where(InsightEntry.survey_id == survey_id)
                                   .order_by(InsightEntry.created_at, InsightEntry.id)))

    def attachment(self, attachment_id: uuid.UUID) -> Attachment | None:
        return self.s.get(Attachment, attachment_id)

    def attachment_by_client_id(self, client_id: uuid.UUID) -> Attachment | None:
        return self.s.scalar(select(Attachment).where(Attachment.client_id == client_id))

    def attachments_of(self, entry_ids: list[uuid.UUID]) -> list[tuple[Attachment, StoredFile]]:
        if not entry_ids:
            return []
        stmt = (select(Attachment, StoredFile).join(StoredFile, StoredFile.id == Attachment.file_id)
                .where(Attachment.entry_id.in_(entry_ids)).order_by(Attachment.created_at, Attachment.id))
        return [(a, f) for a, f in self.s.execute(stmt).all()]

    def count_attachments(self, entry_id: uuid.UUID) -> int:
        return self.s.scalar(select(func.count()).select_from(Attachment).where(Attachment.entry_id == entry_id))

    def users(self, ids: set[uuid.UUID]) -> dict[uuid.UUID, User]:
        if not ids:
            return {}
        return {u.id: u for u in self.s.scalars(select(User).where(User.id.in_(ids)))}

    def revisions(self, entry_id: uuid.UUID) -> list[InsightRevision]:
        return list(self.s.scalars(select(InsightRevision).where(InsightRevision.entry_id == entry_id)
                                   .order_by(InsightRevision.revision)))
