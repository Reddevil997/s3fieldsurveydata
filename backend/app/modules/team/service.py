"""Team performance and attendance use cases (read-only, except the export which stores a file)."""

import uuid
from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from app.core import audit
from app.core.config import Settings
from app.core.errors import Forbidden, ValidationFailed
from app.modules.exports import domain as export_rules
from app.modules.files.service import FilesService
from app.modules.identity.domain import Action, Actor
from app.modules.locations import domain as loc
from app.modules.team import domain
from app.modules.team.repository import TeamRepository


class TeamService:
    def __init__(self, session: Session, settings: Settings):
        self.s = session
        self.cfg = settings
        self.repo = TeamRepository(session)

    def _bounds(self, date_from: date | None, date_to: date | None):
        start = loc.day_bounds(date_from, self.cfg.timezone)[0] if date_from else None
        end = loc.day_bounds(date_to, self.cfg.timezone)[1] if date_to else None
        return start, end

    # ---- performance ------------------------------------------------------------------------
    def performance(self, actor: Actor, date_from: date | None, date_to: date | None,
                    project_id: uuid.UUID | None, now: datetime | None = None) -> dict:
        if not actor.can(Action.VIEW_ALL_SURVEYS):
            raise Forbidden("Not allowed to view team performance")
        if p := domain.range_problem(date_from, date_to, None):
            raise ValidationFailed("Invalid date range", [{"field": "from", "issue": p}])
        now = now or datetime.now(UTC)
        tz = self.cfg.timezone
        today = loc.local_day(now, tz)
        monday = domain.week_start(today)
        start, end = self._bounds(date_from, date_to)

        counts = self.repo.survey_counts(loc.day_bounds(today, tz)[0], loc.day_bounds(monday, tz)[0],
                                         start, end, project_id)
        rejected = self.repo.rejected_counts(start, end)
        days = self.repo.work_days(date_from, date_to)
        stats: dict[uuid.UUID, domain.SurveyorStats] = {}
        for u in self.repo.surveyors():
            c = counts.get(u.id, {})
            stats[u.id] = domain.SurveyorStats(
                surveyor_id=u.id, full_name=u.full_name, username=u.username, status=u.status.value,
                today=c.get("today", 0), week=c.get("week", 0), total=c.get("total", 0),
                flagged=c.get("flagged", 0), rejected=rejected.get(u.id, 0))
        for d in days:
            st = stats.get(d["surveyor_id"])
            if st is None:
                continue
            st.days_worked += 1
            st.hours += domain.hours_between(d["checked_in_at"], d["checked_out_at"], now)
            if st.first_check_in_at is None or d["checked_in_at"] < st.first_check_in_at:
                st.first_check_in_at = d["checked_in_at"]
            if st.last_check_in_at is None or d["checked_in_at"] > st.last_check_in_at:
                st.last_check_in_at = d["checked_in_at"]
            if d["day"] == today:
                st.checked_in_today_at = d["checked_in_at"]
        # A surveyor with no activity at all in the period is listed only if still active.
        listed = [s for s in stats.values()
                  if s.status == "active" or s.total or s.days_worked or s.rejected]
        daily, weekly = self.cfg.surveyor_daily_target, self.cfg.surveyor_weekly_target
        return {
            "today": today, "week_start": monday, "from": date_from, "to": date_to,
            "project_id": project_id,
            "targets": {"daily": daily or None, "weekly": weekly or None},
            "ranking_rule": "Most valid surveys (not flagged) first; ties: fewer rejected, then more hours in the field.",
            "items": [domain.performance_row(pos, s, daily, weekly) for pos, s in domain.rank(listed)],
        }

    # ---- attendance -------------------------------------------------------------------------
    def _attendance_rows(self, date_from: date, date_to: date, surveyor_id: uuid.UUID | None,
                         now: datetime) -> list[dict]:
        people = {u.id: u for u in self.repo.surveyors(surveyor_id)}
        days = [d for d in self.repo.work_days(date_from, date_to, surveyor_id) if d["surveyor_id"] in people]
        surveys = self.repo.surveys_per_work_day([d["id"] for d in days])
        rows = []
        for d in days:
            u = people[d["surveyor_id"]]
            point = lambda lat, lng: {"lat": lat, "lng": lng} if lat is not None else None  # noqa: E731
            rows.append({
                "id": d["id"], "day": d["day"],
                "surveyor": {"id": u.id, "full_name": u.full_name, "username": u.username},
                "checked_in_at": d["checked_in_at"],
                "check_in_location": point(d["in_lat"], d["in_lng"]),
                "checked_out_at": d["checked_out_at"],
                "check_out_location": point(d["out_lat"], d["out_lng"]),
                "auto_closed": d["auto_closed"],
                "status": domain.attendance_status(d["checked_out_at"], d["auto_closed"]),
                "hours": domain.hours_between(d["checked_in_at"], d["checked_out_at"], now),
                "surveys": surveys.get(d["id"], 0),
            })
        return rows

    def attendance(self, actor: Actor, date_from: date | None, date_to: date | None,
                   surveyor_id: uuid.UUID | None, now: datetime | None = None) -> dict:
        if not actor.can(Action.VIEW_ALL_LOCATIONS):
            raise Forbidden("Not allowed to view attendance")
        now = now or datetime.now(UTC)
        today = loc.local_day(now, self.cfg.timezone)
        date_to = date_to or today
        date_from = date_from or date_to.replace(day=1)
        if p := domain.range_problem(date_from, date_to, domain.MAX_ATTENDANCE_DAYS):
            raise ValidationFailed("Invalid date range", [{"field": "from", "issue": p}])
        rows = self._attendance_rows(date_from, date_to, surveyor_id, now)
        return {"from": date_from, "to": date_to, "items": rows,
                "summary": domain.attendance_summary(rows)}

    def export_attendance(self, actor: Actor, date_from: date, date_to: date,
                          surveyor_id: uuid.UUID | None, fmt: str) -> dict:
        if not (actor.can(Action.VIEW_ALL_LOCATIONS) and actor.can(Action.EXPORT)):
            raise Forbidden("Not allowed to export attendance")
        if fmt not in export_rules.FORMATS:
            raise ValidationFailed("Unknown format", [{"field": "format", "issue": "must be xlsx or csv"}])
        if p := domain.range_problem(date_from, date_to, domain.MAX_ATTENDANCE_EXPORT_DAYS):
            raise ValidationFailed("Invalid date range", [{"field": "from", "issue": p}])
        now = datetime.now(UTC)
        rows = self._attendance_rows(date_from, date_to, surveyor_id, now)
        rows.sort(key=lambda r: (r["day"], r["surveyor"]["full_name"].lower()))
        header, table = domain.attendance_table(rows, self.cfg.timezone)
        table = [[export_rules.safe_text(v) for v in row] for row in table]
        summary = [[export_rules.safe_text(v) for v in row]
                   for row in domain.summary_table(domain.attendance_summary(rows))]
        if fmt == "csv":
            data = export_rules.to_csv(header, table)
        else:
            data = domain.to_xlsx({"Attendance": (header, table),
                                   "Summary": (domain.SUMMARY_COLUMNS, summary)})
        name = domain.export_filename(date_from, date_to, fmt)
        stored = FilesService(self.s, self.cfg).store_bytes(actor, name, export_rules.FORMATS[fmt], data)
        audit.record(self.s, actor, "attendance.export", "attendance", None, format=fmt, rows=len(table),
                     file_id=stored.id, date_from=date_from.isoformat(), date_to=date_to.isoformat(),
                     surveyor_id=surveyor_id)
        self.s.commit()
        return {"file_id": stored.id, "filename": name, "rows": len(table)}
