"""Impression use cases (admins; the Claude connector calls create with Actor(via="mcp"))."""

import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core import audit
from app.core.config import Settings
from app.core.errors import Forbidden, NotFound, ValidationFailed
from app.core.pagination import build_page
from app.models import Impression
from app.modules.identity.domain import Actor
from app.modules.impressions import domain
from app.modules.impressions.repository import ImpressionsRepository


def _person(u) -> dict | None:
    return {"id": u.id, "full_name": u.full_name} if u else None


class ImpressionsService:
    def __init__(self, session: Session, settings: Settings):
        self.s = session
        self.cfg = settings
        self.repo = ImpressionsRepository(session)

    def _require_admin(self, actor: Actor) -> None:
        if not domain.may_manage(is_admin=actor.is_admin):
            raise Forbidden("Only admins can use impressions")

    def _out_many(self, rows: list[Impression]) -> list[dict]:
        users = self.repo.users({r.created_by_id for r in rows} | {r.reviewed_by_id for r in rows})
        return [{
            "id": r.id, "project_id": r.project_id, "survey_id": r.survey_id, "scope": r.scope,
            "summary": r.summary, "structured": r.structured or {},
            "created_by": _person(users.get(r.created_by_id)), "via": r.via,
            "reviewed_by": _person(users.get(r.reviewed_by_id)), "reviewed_at": r.reviewed_at,
            "created_at": r.created_at,
        } for r in rows]

    def list(self, actor: Actor, project_id, survey_id, reviewed, cursor, limit) -> dict:
        self._require_admin(actor)
        rows, lim = self.repo.list(project_id, survey_id, reviewed, cursor, limit)
        page = build_page(rows, lim, lambda r: r)
        page["items"] = self._out_many(page["items"])
        return page

    def get(self, actor: Actor, impression_id: uuid.UUID) -> dict:
        self._require_admin(actor)
        r = self.repo.get(impression_id)
        if not r:
            raise NotFound("Impression not found")
        return self._out_many([r])[0]

    def create(self, actor: Actor, data: dict) -> dict:
        self._require_admin(actor)
        problems = domain.impression_problems(data["scope"], data.get("survey_id"), data["summary"],
                                              data.get("structured"))
        if not self.repo.project(data["project_id"]):
            problems.append({"field": "project_id", "issue": "project not found"})
        if data.get("survey_id"):
            sv = self.repo.survey(data["survey_id"])
            if not sv or sv.project_id != data["project_id"]:
                problems.append({"field": "survey_id", "issue": "not a survey of this project"})
        if problems:
            raise ValidationFailed("Invalid impression", problems)
        r = self.repo.add(Impression(
            project_id=data["project_id"], survey_id=data.get("survey_id"), scope=data["scope"],
            summary=data["summary"].strip(), structured=data.get("structured") or {},
            created_by_id=actor.user_id, via=(actor.via or "app")[:8],
        ))
        audit.record(self.s, actor, "impression.create", "impression", r.id, scope=r.scope)
        self.s.commit()
        return self._out_many([r])[0]

    def review(self, actor: Actor, impression_id: uuid.UUID) -> dict:
        self._require_admin(actor)
        r = self.repo.get(impression_id, lock=True)
        if not r:
            raise NotFound("Impression not found")
        if r.reviewed_at is None:
            r.reviewed_by_id = actor.user_id
            r.reviewed_at = datetime.now(UTC)
            audit.record(self.s, actor, "impression.review", "impression", r.id)
        self.s.commit()
        return self._out_many([r])[0]
