"""Questionnaire use cases. Each public method is one transaction, except the helpers marked
"no commit", which other modules call inside their own transaction.

A project has at most one approved version at a time: approving a version retires every other
approved version in the same project. Surveyors only ever see that version.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core import audit
from app.core.config import Settings, get_settings
from app.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.core.pagination import build_page
from app.models.questionnaires import Questionnaire, QuestionnaireVersion
from app.modules.identity.domain import Action, Actor, Role
from app.modules.projects.service import ProjectService
from app.modules.questionnaires import domain
from app.modules.questionnaires.domain import VersionStatus
from app.modules.questionnaires.repository import QuestionnaireRepository


def _summary(v: QuestionnaireVersion | None) -> dict | None:
    if v is None:
        return None
    return {"id": v.id, "version": v.version, "status": VersionStatus(v.status).value, "source": v.source,
            "frozen": v.frozen, "created_at": v.created_at, "approved_at": v.approved_at}


def version_out(v: QuestionnaireVersion, project_id: uuid.UUID) -> dict:
    return {"id": v.id, "questionnaire_id": v.questionnaire_id, "project_id": project_id,
            "version": v.version, "definition": v.definition, "status": VersionStatus(v.status).value,
            "source": v.source, "notes": v.notes, "created_by": v.created_by_id,
            "created_at": v.created_at, "approved_by": v.approved_by_id, "approved_at": v.approved_at,
            "frozen": v.frozen}


def _definition_errors(defn) -> None:
    errors = domain.validate_definition(defn)
    if errors:
        raise ValidationFailed(
            "Questionnaire definition is invalid",
            [{"field": f"definition.{e['path']}".rstrip("."), "issue": e["issue"]} for e in errors])


class QuestionnaireService:
    def __init__(self, session: Session, settings: Settings | None = None):
        self.s = session
        self.cfg = settings or get_settings()
        self.repo = QuestionnaireRepository(session)
        self.projects = ProjectService(session, self.cfg)

    # ---- helpers ---------------------------------------------------------
    def _require(self, actor: Actor, action: Action, what: str) -> None:
        if not actor.can(action):
            raise Forbidden(f"Not allowed to {what}")

    def _source(self, actor: Actor, requested: str | None) -> str:
        if requested:
            return requested
        return "claude" if actor.via == "mcp" else "manual"

    def _questionnaire(self, questionnaire_id: uuid.UUID) -> Questionnaire:
        q = self.repo.get(questionnaire_id)
        if not q or not self.projects.repo.get(q.project_id):
            raise NotFound("Questionnaire not found")
        return q

    def _version(self, version_id: uuid.UUID, lock: bool = False) -> tuple[QuestionnaireVersion, Questionnaire]:
        v = self.repo.version(version_id, lock=lock)
        if not v:
            raise NotFound("Questionnaire version not found")
        return v, self._questionnaire(v.questionnaire_id)

    def _out(self, q: Questionnaire, versions: list[QuestionnaireVersion]) -> dict:
        approved = [v for v in versions if v.status == VersionStatus.APPROVED]
        return {"id": q.id, "project_id": q.project_id, "title": q.title, "created_at": q.created_at,
                "latest_version": _summary(versions[-1] if versions else None),
                "approved_version": _summary(approved[-1] if approved else None)}

    def _transition(self, actor: Actor, v: QuestionnaireVersion, action: str) -> VersionStatus:
        nxt = domain.transition(action, VersionStatus(v.status))
        if nxt is None:
            raise Conflict(f"Cannot {action} a version that is {VersionStatus(v.status).value}",
                           [{"field": "status", "issue": VersionStatus(v.status).value}])
        return nxt

    # ---- queries ---------------------------------------------------------
    def validate(self, actor: Actor, definition) -> dict:
        if not actor.is_admin:
            raise Forbidden("Not allowed to validate questionnaires")
        errors = domain.validate_definition(definition)
        return {"valid": not errors, "errors": errors}

    def list_for_project(self, actor: Actor, project_id: uuid.UUID, cursor, limit) -> dict:
        if not actor.is_admin:
            raise Forbidden("Not allowed to list questionnaires")
        self.projects.visible_project(actor, project_id)
        rows, lim = self.repo.list_questionnaires(project_id, cursor, limit)
        by_q: dict[uuid.UUID, list[QuestionnaireVersion]] = {}
        for v in self.repo.versions([q.id for q in rows[:lim]]):
            by_q.setdefault(v.questionnaire_id, []).append(v)
        return build_page(rows, lim, lambda q: self._out(q, by_q.get(q.id, [])))

    def get(self, actor: Actor, questionnaire_id: uuid.UUID) -> dict:
        if not actor.is_admin:
            raise Forbidden("Not allowed to view questionnaires")
        q = self._questionnaire(questionnaire_id)
        versions = self.repo.versions([q.id])
        return {**self._out(q, versions), "versions": [version_out(v, q.project_id) for v in versions]}

    def get_version(self, actor: Actor, version_id: uuid.UUID) -> dict:
        v, q = self._version(version_id)
        if not actor.is_admin:
            # surveyors may read a version they can collect with (or already used, i.e. frozen)
            if not (actor.role == Role.SURVEYOR and self.projects.is_assigned(q.project_id, actor.user_id)
                    and (v.status == VersionStatus.APPROVED or v.frozen)):
                raise NotFound("Questionnaire version not found")
        return version_out(v, q.project_id)

    def active_for_project(self, actor: Actor, project_id: uuid.UUID) -> dict:
        self.projects.visible_project(actor, project_id)
        v = self.approved_version(project_id)
        if v is None:
            raise NotFound("No approved questionnaire for this project")
        return version_out(v, project_id)

    # ---- for other modules (read-only / no commit) -------------------------
    def approved_version(self, project_id: uuid.UUID) -> QuestionnaireVersion | None:
        """The version surveyors collect with for this project, or None."""
        rows = self.repo.approved_in_project(project_id)
        return rows[0] if rows else None

    def version_for_submission(self, version_id: uuid.UUID) -> QuestionnaireVersion | None:
        """The version row (any status) with its definition, for re-validating a survey."""
        return self.repo.version(version_id)

    def project_of_version(self, version_id: uuid.UUID) -> uuid.UUID | None:
        v = self.repo.version(version_id)
        q = self.repo.get(v.questionnaire_id) if v else None
        return q.project_id if q else None

    def mark_frozen(self, version_id: uuid.UUID) -> None:
        """No commit. Called by the surveys module when a survey first uses this version."""
        self.repo.set_frozen(version_id)

    # ---- commands --------------------------------------------------------
    def create(self, actor: Actor, project_id: uuid.UUID, data: dict) -> dict:
        self._require(actor, Action.QUESTIONNAIRES_EDIT, "create questionnaires")
        project = self.projects.visible_project(actor, project_id)
        _definition_errors(data["definition"])
        title = data["title"].strip()
        if not title:
            raise ValidationFailed("Invalid title", [{"field": "title", "issue": "must not be blank"}])
        q = self.repo.add(Questionnaire(project_id=project.id, title=title, created_by_id=actor.user_id))
        v = self.repo.add(QuestionnaireVersion(
            questionnaire_id=q.id, version=1, definition=data["definition"], status=VersionStatus.DRAFT.value,
            source=self._source(actor, data.get("source")), notes=data.get("notes") or "",
            created_by_id=actor.user_id))
        audit.record(self.s, actor, "questionnaire.create", "questionnaire", q.id, version_id=str(v.id))
        self.s.commit()
        return {**self._out(q, [v]), "versions": [version_out(v, q.project_id)]}

    def new_version(self, actor: Actor, questionnaire_id: uuid.UUID, data: dict) -> dict:
        self._require(actor, Action.QUESTIONNAIRES_EDIT, "edit questionnaires")
        q = self._questionnaire(questionnaire_id)
        _definition_errors(data["definition"])
        v = self.repo.add(QuestionnaireVersion(
            questionnaire_id=q.id, version=self.repo.next_version_number(q.id),
            definition=data["definition"], status=VersionStatus.DRAFT.value,
            source=self._source(actor, data.get("source")), notes=data.get("notes") or "",
            created_by_id=actor.user_id))
        audit.record(self.s, actor, "questionnaire.new_version", "questionnaire_version", v.id, version=v.version)
        self.s.commit()
        return version_out(v, q.project_id)

    def edit_version(self, actor: Actor, version_id: uuid.UUID, data: dict) -> dict:
        self._require(actor, Action.QUESTIONNAIRES_EDIT, "edit questionnaires")
        v, q = self._version(version_id, lock=True)
        if not domain.editable(VersionStatus(v.status), v.frozen):
            raise Conflict("Only draft versions can be edited; create a new version instead",
                           [{"field": "status", "issue": VersionStatus(v.status).value}])
        _definition_errors(data["definition"])
        v.definition = data["definition"]
        if data.get("notes") is not None:
            v.notes = data["notes"]
        audit.record(self.s, actor, "questionnaire.edit_version", "questionnaire_version", v.id)
        self.s.commit()
        self.s.refresh(v)
        return version_out(v, q.project_id)

    def submit(self, actor: Actor, version_id: uuid.UUID) -> dict:
        self._require(actor, Action.QUESTIONNAIRES_EDIT, "submit questionnaires")
        v, q = self._version(version_id, lock=True)
        v.status = self._transition(actor, v, "submit").value
        audit.record(self.s, actor, "questionnaire.submit", "questionnaire_version", v.id)
        self.s.commit()
        self.s.refresh(v)
        return version_out(v, q.project_id)

    def approve(self, actor: Actor, version_id: uuid.UUID) -> dict:
        self._require(actor, Action.QUESTIONNAIRES_APPROVE, "approve questionnaires")
        v, q = self._version(version_id, lock=True)
        nxt = self._transition(actor, v, "approve")
        _definition_errors(v.definition)  # never approve something the rules reject
        retired = []
        for other in self.repo.approved_in_project(q.project_id, lock=True):
            if other.id != v.id:
                other.status = VersionStatus.RETIRED.value
                retired.append(str(other.id))
        self.s.flush()
        v.status = nxt.value
        v.approved_by_id = actor.user_id
        v.approved_at = datetime.now(UTC)
        audit.record(self.s, actor, "questionnaire.approve", "questionnaire_version", v.id, retired=retired)
        self.s.commit()
        self.s.refresh(v)
        return version_out(v, q.project_id)

    def reject(self, actor: Actor, version_id: uuid.UUID, reason: str) -> dict:
        self._require(actor, Action.QUESTIONNAIRES_APPROVE, "reject questionnaires")
        v, q = self._version(version_id, lock=True)
        v.status = self._transition(actor, v, "reject").value
        stamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
        v.notes = (f"{v.notes}\n\n" if v.notes else "") + f"Rejected {stamp}: {reason.strip()}"
        audit.record(self.s, actor, "questionnaire.reject", "questionnaire_version", v.id, reason=reason)
        self.s.commit()
        self.s.refresh(v)
        return version_out(v, q.project_id)
