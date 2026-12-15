import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.pagination import paginate
from app.models import Impression, Project, Survey, User


class ImpressionsRepository:
    def __init__(self, session: Session):
        self.s = session

    def add(self, obj):
        self.s.add(obj)
        self.s.flush()
        return obj

    def get(self, impression_id: uuid.UUID, lock: bool = False) -> Impression | None:
        stmt = select(Impression).where(Impression.id == impression_id)
        if lock:
            stmt = stmt.with_for_update()
        return self.s.scalar(stmt)

    def project(self, project_id: uuid.UUID) -> Project | None:
        p = self.s.get(Project, project_id)
        return p if p and not p.deleted else None

    def survey(self, survey_id: uuid.UUID) -> Survey | None:
        sv = self.s.get(Survey, survey_id)
        return sv if sv and not sv.deleted else None

    def list(self, project_id, survey_id, reviewed: bool | None, cursor, limit):
        stmt = select(Impression)
        if project_id:
            stmt = stmt.where(Impression.project_id == project_id)
        if survey_id:
            stmt = stmt.where(Impression.survey_id == survey_id)
        if reviewed is True:
            stmt = stmt.where(Impression.reviewed_at.is_not(None))
        elif reviewed is False:
            stmt = stmt.where(Impression.reviewed_at.is_(None))
        stmt, lim = paginate(stmt, Impression.created_at, Impression.id, cursor, limit)
        return list(self.s.scalars(stmt)), lim

    def users(self, ids: set) -> dict:
        ids = {i for i in ids if i}
        if not ids:
            return {}
        return {u.id: u for u in self.s.scalars(select(User).where(User.id.in_(ids)))}
