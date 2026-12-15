"""Project, assignment and document use cases. Each public method is one transaction.

Other modules may call `is_assigned` (read-only) to check that a surveyor works on a project.
"""

import uuid
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core import audit
from app.core.config import Settings, get_settings
from app.core.errors import Forbidden, NotFound, ValidationFailed
from app.core.pagination import build_page, encode_cursor
from app.models.identity import UserStatus
from app.models.projects import Document, Project, ProjectAssignment
from app.modules.identity.domain import Action, Actor, Role
from app.modules.projects import domain
from app.modules.projects.repository import ProjectRepository


def project_out(p: Project) -> dict:
    return {
        "id": p.id, "name": p.name, "brief": p.brief, "target_audience": p.target_audience,
        "goals": p.goals, "target_count": p.target_count,
        "respondent_fields": list(p.respondent_fields or []), "status": str(p.status),
        "created_by_id": p.created_by_id, "created_at": p.created_at, "updated_at": p.updated_at,
    }


def _assignment_out(a: ProjectAssignment, u) -> dict:
    return {"id": a.id, "surveyor": {"id": u.id, "full_name": u.full_name, "username": u.username},
            "starts_on": a.starts_on, "ends_on": a.ends_on, "active": a.active}


def _document_out(d: Document, f) -> dict:
    return {"id": d.id, "project_id": d.project_id, "title": d.title, "tags": list(d.tags or []),
            "file": {"id": f.id, "filename": f.filename, "content_type": f.content_type,
                     "size_bytes": f.size_bytes},
            "created_at": d.created_at}


def _pair_page(rows: list, lim: int, to_item) -> dict:
    """Page for rows of (entity, related) tuples ordered by entity.created_at, entity.id."""
    more = len(rows) > lim
    rows = rows[:lim]
    nxt = encode_cursor(rows[-1][0].created_at, rows[-1][0].id) if more and rows else None
    return {"items": [to_item(*r) for r in rows], "next_cursor": nxt}


def _invalid(field: str, issue: str) -> ValidationFailed:
    return ValidationFailed(f"Invalid {field}", [{"field": field, "issue": issue}])


class ProjectService:
    def __init__(self, session: Session, settings: Settings | None = None):
        self.s = session
        self.cfg = settings or get_settings()
        self.repo = ProjectRepository(session)

    # ---- helpers ---------------------------------------------------------
    def today(self) -> date:
        return datetime.now(ZoneInfo(self.cfg.timezone)).date()

    def _require(self, actor: Actor, action: Action, what: str) -> None:
        if not actor.can(action):
            raise Forbidden(f"Not allowed to {what}")

    def _project(self, project_id: uuid.UUID) -> Project:
        p = self.repo.get(project_id)
        if not p:
            raise NotFound("Project not found")
        return p

    def _visible_project(self, actor: Actor, project_id: uuid.UUID) -> Project:
        p = self._project(project_id)
        if actor.is_admin:
            return p
        if actor.role == Role.SURVEYOR and domain.surveyor_can_work_on(
                str(p.status), self.repo.assignment_in_force(p.id, actor.user_id, self.today())):
            return p
        raise NotFound("Project not found")  # do not reveal projects a surveyor is not on

    # ---- queries for other modules ----------------------------------------
    def is_assigned(self, project_id: uuid.UUID, surveyor_id: uuid.UUID, on: date | None = None) -> bool:
        """True if the project is active and the surveyor's assignment is in force on `on`."""
        p = self.repo.get(project_id)
        return bool(p) and domain.surveyor_can_work_on(
            str(p.status), self.repo.assignment_in_force(project_id, surveyor_id, on or self.today()))

    def visible_project(self, actor: Actor, project_id: uuid.UUID) -> Project:
        """The project if the actor may see it, else NotFound. Read-only."""
        return self._visible_project(actor, project_id)

    # ---- projects --------------------------------------------------------
    def list_projects(self, actor: Actor, status: str | None, q: str | None, cursor, limit) -> dict:
        if actor.is_admin:
            rows, lim = self.repo.list_projects(status, q, cursor, limit)
        elif actor.role == Role.SURVEYOR:
            rows, lim = self.repo.list_projects(domain.ProjectStatus.ACTIVE.value, q, cursor, limit,
                                       surveyor_id=actor.user_id, today=self.today())
            if status and status != domain.ProjectStatus.ACTIVE:
                rows = []
        else:
            raise Forbidden("Not allowed to list projects")
        return build_page(rows, lim, project_out)

    def get_project(self, actor: Actor, project_id: uuid.UUID) -> dict:
        return project_out(self._visible_project(actor, project_id))

    def create_project(self, actor: Actor, data: dict) -> dict:
        self._require(actor, Action.PROJECTS_EDIT, "create projects")
        fields = [f.strip() for f in data.get("respondent_fields") or []]
        if p := domain.respondent_fields_problem(fields):
            raise _invalid("respondent_fields", p)
        if not data["name"].strip():
            raise _invalid("name", "must not be blank")
        project = self.repo.add(Project(
            name=data["name"].strip(), brief=data.get("brief", ""),
            target_audience=data.get("target_audience", ""), goals=data.get("goals", ""),
            target_count=data.get("target_count", 0), respondent_fields=fields,
            status=domain.ProjectStatus.DRAFT.value, created_by_id=actor.user_id,
        ))
        audit.record(self.s, actor, "project.create", "project", project.id)
        self.s.commit()
        return project_out(project)

    def update_project(self, actor: Actor, project_id: uuid.UUID, data: dict) -> dict:
        self._require(actor, Action.PROJECTS_EDIT, "edit projects")
        project = self._project(project_id)
        if "respondent_fields" in data and data["respondent_fields"] is not None:
            fields = [f.strip() for f in data["respondent_fields"]]
            if p := domain.respondent_fields_problem(fields):
                raise _invalid("respondent_fields", p)
            data["respondent_fields"] = fields
        if data.get("name") is not None:
            data["name"] = data["name"].strip()
            if not data["name"]:
                raise _invalid("name", "must not be blank")
        changed = []
        for k in ("name", "brief", "target_audience", "goals", "target_count", "respondent_fields", "status"):
            if data.get(k) is not None:
                setattr(project, k, data[k])
                changed.append(k)
        audit.record(self.s, actor, "project.update", "project", project.id, fields=changed)
        self.s.commit()
        self.s.refresh(project)
        return project_out(project)

    def delete_project(self, actor: Actor, project_id: uuid.UUID) -> None:
        self._require(actor, Action.DELETE_DATA, "delete projects")
        project = self._project(project_id)
        project.deleted = True
        audit.record(self.s, actor, "project.delete", "project", project.id)
        self.s.commit()

    def stats(self, actor: Actor, project_id: uuid.UUID) -> dict:
        if not actor.is_admin:
            raise Forbidden("Not allowed to view project statistics")
        project = self._project(project_id)
        tz = ZoneInfo(self.cfg.timezone)
        start = datetime.combine(self.today(), time.min, tzinfo=tz)
        total, today, rows = self.repo.stats(project.id, start, start + timedelta(days=1))
        return {"surveys_total": total, "surveys_today": today, "target_count": project.target_count,
                "by_surveyor": [{"surveyor_id": i, "full_name": n, "count": c} for i, n, c in rows]}

    # ---- assignments -----------------------------------------------------
    def list_assignments(self, actor: Actor, project_id: uuid.UUID, cursor, limit) -> dict:
        if not actor.is_admin:
            raise Forbidden("Not allowed to view assignments")
        self._project(project_id)
        rows, lim = self.repo.list_assignments(project_id, cursor, limit)
        return _pair_page(rows, lim, _assignment_out)

    def assign(self, actor: Actor, project_id: uuid.UUID, surveyor_ids: list[uuid.UUID],
               starts_on: date | None, ends_on: date | None) -> dict:
        """Add surveyors. Surveyors already actively assigned are left as they are; a previously
        removed assignment is re-activated with the new dates."""
        self._require(actor, Action.ASSIGN_SURVEYORS, "assign surveyors")
        project = self._project(project_id)
        if p := domain.date_range_problem(starts_on, ends_on):
            raise _invalid("ends_on", p)
        ids = list(dict.fromkeys(surveyor_ids))
        users = self.repo.users(ids)
        bad = [{"field": f"surveyor_ids[{i}]", "issue": "not an active surveyor"}
               for i, sid in enumerate(ids)
               if sid not in users or users[sid].role != Role.SURVEYOR
               or users[sid].status != UserStatus.ACTIVE]
        if bad:
            raise ValidationFailed("Some users cannot be assigned", bad)
        added = []
        for sid in ids:
            a = self.repo.assignment(project.id, sid)
            if a is None:
                self.repo.add(ProjectAssignment(project_id=project.id, surveyor_id=sid,
                                                assigned_by_id=actor.user_id, starts_on=starts_on,
                                                ends_on=ends_on, active=True))
                added.append(sid)
            elif not a.active:
                a.active, a.starts_on, a.ends_on, a.assigned_by_id = True, starts_on, ends_on, actor.user_id
                added.append(sid)
        audit.record(self.s, actor, "project.assign", "project", project.id, surveyor_ids=[str(i) for i in added])
        self.s.commit()
        rows, lim = self.repo.list_assignments(project.id, None, 200)
        return _pair_page(rows, lim, _assignment_out)

    def unassign(self, actor: Actor, project_id: uuid.UUID, surveyor_id: uuid.UUID) -> None:
        """Ends an assignment. Kept as inactive so history stays attributable."""
        self._require(actor, Action.ASSIGN_SURVEYORS, "remove assignments")
        self._project(project_id)
        a = self.repo.assignment(project_id, surveyor_id)
        if not a or not a.active:
            raise NotFound("Assignment not found")
        a.active = False
        audit.record(self.s, actor, "project.unassign", "project", project_id, surveyor_id=str(surveyor_id))
        self.s.commit()

    def surveyor_projects(self, actor: Actor, surveyor_id: uuid.UUID, cursor, limit) -> dict:
        if not actor.is_admin and actor.user_id != surveyor_id:
            raise Forbidden("Not allowed to view this surveyor's projects")
        u = self.repo.user(surveyor_id)
        if not u or u.status == UserStatus.DELETED:
            raise NotFound("User not found")
        if actor.is_admin:  # admins see every project the surveyor is on, including future ones
            rows, lim = self.repo.list_projects(None, None, cursor, limit, surveyor_id=surveyor_id)
        else:
            rows, lim = self.repo.list_projects(domain.ProjectStatus.ACTIVE.value, None, cursor, limit,
                                       surveyor_id=surveyor_id, today=self.today())
        return build_page(rows, lim, project_out)

    # ---- documents -------------------------------------------------------
    def list_documents(self, actor: Actor, project_id: uuid.UUID, tag: str | None, cursor, limit) -> dict:
        if not actor.is_admin:
            raise Forbidden("Not allowed to view project documents")
        self._project(project_id)
        rows, lim = self.repo.list_documents(project_id, tag.strip().lower() if tag else None, cursor, limit)
        return _pair_page(rows, lim, _document_out)

    def add_document(self, actor: Actor, project_id: uuid.UUID, data: dict) -> dict:
        self._require(actor, Action.PROJECTS_EDIT, "add documents")
        project = self._project(project_id)
        f = self.repo.file(data["file_id"])
        if not f:
            raise _invalid("file_id", "no uploaded file with this id")
        tags = domain.normalize_tags(data.get("tags") or [])
        if p := domain.tags_problem(tags):
            raise _invalid("tags", p)
        title = data["title"].strip()
        if not title:
            raise _invalid("title", "must not be blank")
        doc = self.repo.add(Document(project_id=project.id, file_id=f.id, title=title, tags=tags,
                                     uploaded_by_id=actor.user_id))
        audit.record(self.s, actor, "document.create", "document", doc.id, project_id=str(project.id))
        self.s.commit()
        return _document_out(doc, f)

    def _document(self, doc_id: uuid.UUID) -> Document:
        d = self.repo.document(doc_id)
        if not d or not self.repo.get(d.project_id):
            raise NotFound("Document not found")
        return d

    def update_document(self, actor: Actor, doc_id: uuid.UUID, data: dict) -> dict:
        self._require(actor, Action.PROJECTS_EDIT, "edit documents")
        d = self._document(doc_id)
        if data.get("title") is not None:
            if not data["title"].strip():
                raise _invalid("title", "must not be blank")
            d.title = data["title"].strip()
        if data.get("tags") is not None:
            tags = domain.normalize_tags(data["tags"])
            if p := domain.tags_problem(tags):
                raise _invalid("tags", p)
            d.tags = tags
        audit.record(self.s, actor, "document.update", "document", d.id)
        self.s.commit()
        self.s.refresh(d)
        return _document_out(d, self.repo.file(d.file_id))

    def delete_document(self, actor: Actor, doc_id: uuid.UUID) -> None:
        self._require(actor, Action.PROJECTS_EDIT, "delete documents")
        d = self._document(doc_id)
        audit.record(self.s, actor, "document.delete", "document", d.id, project_id=str(d.project_id))
        self.repo.delete(d)
        self.s.commit()
