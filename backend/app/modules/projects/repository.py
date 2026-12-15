import uuid
from datetime import date, datetime

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.pagination import paginate
from app.models.identity import User
from app.models.projects import Document, Project, ProjectAssignment, ProjectStatus
from app.models.recordings import StoredFile
from app.models.surveys import Survey


def _in_force(today: date):
    return and_(
        ProjectAssignment.active.is_(True),
        or_(ProjectAssignment.starts_on.is_(None), ProjectAssignment.starts_on <= today),
        or_(ProjectAssignment.ends_on.is_(None), ProjectAssignment.ends_on >= today),
    )


class ProjectRepository:
    def __init__(self, session: Session):
        self.s = session

    # ---- projects --------------------------------------------------------
    def get(self, project_id: uuid.UUID) -> Project | None:
        p = self.s.get(Project, project_id)
        return p if p and not p.deleted else None

    def add(self, obj):
        self.s.add(obj)
        self.s.flush()
        return obj

    def list_projects(self, status: str | None, q: str | None, cursor, limit,
             surveyor_id: uuid.UUID | None = None, today: date | None = None):
        """With surveyor_id: projects where the surveyor's assignment is active and, if `today`
        is given, in force on that day."""
        stmt = select(Project).where(Project.deleted.is_(False))
        if surveyor_id is not None:
            cond = [ProjectAssignment.project_id == Project.id,
                    ProjectAssignment.surveyor_id == surveyor_id,
                    ProjectAssignment.active.is_(True)]
            if today is not None:
                cond.append(_in_force(today))
            stmt = stmt.where(select(ProjectAssignment.id).where(*cond).exists())
        if status:
            stmt = stmt.where(Project.status == status)
        if q:
            stmt = stmt.where(Project.name.ilike(f"%{q}%"))
        stmt, lim = paginate(stmt, Project.created_at, Project.id, cursor, limit)
        return list(self.s.scalars(stmt)), lim

    def stats(self, project_id: uuid.UUID, day_start: datetime, day_end: datetime):
        base = (Survey.project_id == project_id, Survey.deleted.is_(False))
        total = self.s.scalar(select(func.count()).select_from(Survey).where(*base)) or 0
        today = self.s.scalar(select(func.count()).select_from(Survey).where(
            *base, Survey.submitted_at >= day_start, Survey.submitted_at < day_end)) or 0
        rows = self.s.execute(
            select(User.id, User.full_name, func.count(Survey.id))
            .join(Survey, Survey.surveyor_id == User.id)
            .where(*base).group_by(User.id, User.full_name)
            .order_by(func.count(Survey.id).desc(), User.full_name)
        ).all()
        return total, today, rows

    # ---- assignments -----------------------------------------------------
    def assignment(self, project_id: uuid.UUID, surveyor_id: uuid.UUID) -> ProjectAssignment | None:
        return self.s.scalar(select(ProjectAssignment).where(
            ProjectAssignment.project_id == project_id, ProjectAssignment.surveyor_id == surveyor_id))

    def assignment_in_force(self, project_id: uuid.UUID, surveyor_id: uuid.UUID, today: date) -> bool:
        return self.s.scalar(select(select(ProjectAssignment.id).where(
            ProjectAssignment.project_id == project_id, ProjectAssignment.surveyor_id == surveyor_id,
            _in_force(today)).exists())) or False

    def list_assignments(self, project_id: uuid.UUID, cursor, limit):
        stmt = (select(ProjectAssignment, User).join(User, User.id == ProjectAssignment.surveyor_id)
                .where(ProjectAssignment.project_id == project_id))
        stmt, lim = paginate(stmt, ProjectAssignment.created_at, ProjectAssignment.id, cursor, limit)
        return list(self.s.execute(stmt).all()), lim

    def users(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, User]:
        if not ids:
            return {}
        return {u.id: u for u in self.s.scalars(select(User).where(User.id.in_(ids)))}

    def user(self, user_id: uuid.UUID) -> User | None:
        return self.s.get(User, user_id)

    # ---- documents -------------------------------------------------------
    def file(self, file_id: uuid.UUID) -> StoredFile | None:
        return self.s.get(StoredFile, file_id)

    def document(self, doc_id: uuid.UUID) -> Document | None:
        return self.s.get(Document, doc_id)

    def list_documents(self, project_id: uuid.UUID, tag: str | None, cursor, limit):
        stmt = (select(Document, StoredFile).join(StoredFile, StoredFile.id == Document.file_id)
                .where(Document.project_id == project_id))
        if tag:
            stmt = stmt.where(Document.tags.contains([tag]))
        stmt, lim = paginate(stmt, Document.created_at, Document.id, cursor, limit)
        return list(self.s.execute(stmt).all()), lim

    def delete(self, obj) -> None:
        self.s.delete(obj)


__all__ = ["ProjectRepository", "ProjectStatus"]
