"""Survey exports (one row per survey, one column per question key)."""

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core import audit
from app.core.config import Settings
from app.core.errors import Forbidden, NotFound, ValidationFailed
from app.modules.exports import domain
from app.modules.exports.repository import ExportRepository
from app.modules.files.service import FilesService
from app.modules.identity.domain import Action, Actor
from app.modules.locations import domain as loc


class ExportService:
    def __init__(self, session: Session, settings: Settings):
        self.s = session
        self.cfg = settings
        self.repo = ExportRepository(session)

    def build(self, actor: Actor, project_id, date_from, date_to, fmt: str) -> dict:
        """Build the export file and store it. Returns {file_id, filename, rows}."""
        if not actor.can(Action.EXPORT):
            raise Forbidden("Not allowed to export survey data")
        if fmt not in domain.FORMATS:
            raise ValidationFailed("Unknown format", [{"field": "format", "issue": "must be xlsx or csv"}])
        if p := domain.range_problem(date_from, date_to):
            raise ValidationFailed("Invalid date range", [{"field": "from", "issue": p}])
        project = self.repo.project(project_id)
        if project is None:
            raise NotFound("Project not found")
        start = loc.day_bounds(date_from, self.cfg.timezone)[0] if date_from else None
        end = loc.day_bounds(date_to, self.cfg.timezone)[1] if date_to else None
        surveys = self.repo.surveys(project.id, start, end)
        definitions = self.repo.definitions(list({s["version_id"] for s in surveys}))
        header, rows = domain.build_table(surveys, definitions, list(project.respondent_fields or []),
                                          self.cfg.timezone)
        data = (domain.to_csv(header, rows) if fmt == "csv"
                else domain.to_xlsx(header, rows, project.name))
        now = datetime.now(UTC)
        name = domain.filename(project.name, fmt, now)
        stored = FilesService(self.s, self.cfg).store_bytes(actor, name, domain.FORMATS[fmt], data)
        audit.record(self.s, actor, "export.create", "project", project.id, format=fmt, rows=len(rows), file_id=stored.id,
                     date_from=date_from.isoformat() if date_from else None,
                     date_to=date_to.isoformat() if date_to else None)
        self.s.commit()
        return {"file_id": stored.id, "filename": name, "rows": len(rows)}
