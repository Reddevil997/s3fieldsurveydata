"""Survey use cases and the admin dashboard. Each public method is one transaction."""

import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy.orm import Session

from app.core import audit
from app.core.config import Settings
from app.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.core.pagination import encode_cursor
from app.models.locations import LocationPoint
from app.models.surveys import Answer, Respondent, Survey
from app.modules.identity.domain import Action, Actor
from app.modules.locations import domain as loc
from app.modules.locations.repository import LocationRepository, geo
from app.modules.locations.service import derived_client_id
from app.modules.questionnaires.domain import validate_answers
from app.modules.questionnaires.service import QuestionnaireService
from app.modules.surveys import domain
from app.modules.surveys.repository import SurveyRepository
from app.modules.sync.repository import SyncRepository
from app.modules.sync.service import run_idempotent

_KIND_ERRORS = {"not_found": NotFound, "forbidden": Forbidden, "conflict": Conflict}


def _location(lat, lng, accuracy=None) -> dict | None:
    return None if lat is None else {"lat": lat, "lng": lng, "accuracy_m": accuracy}


def summary_out(row) -> dict:
    sv, full_name, code, _profile, lat, lng = row
    return {"id": sv.id, "client_id": sv.client_id, "project_id": sv.project_id,
            "surveyor": {"id": sv.surveyor_id, "full_name": full_name}, "respondent_code": code,
            "submitted_at": sv.submitted_at, "language": sv.language,
            "location": _location(lat, lng, sv.location_accuracy_m), "flags": sv.flags or []}


class SurveyService:
    def __init__(self, session: Session, settings: Settings):
        self.s = session
        self.cfg = settings
        self.repo = SurveyRepository(session)

    # ---- submit ----------------------------------------------------------
    def submit(self, actor: Actor, data: dict) -> tuple[dict, bool]:
        client_id = data["client_id"]

        def load(server_id: str) -> dict:
            sv = self.repo.get_by_id_any(uuid.UUID(server_id))
            code = self.s.get(Respondent, sv.respondent_id).code
            return {"id": sv.id, "client_id": sv.client_id, "respondent_code": code,
                    "flags": sv.flags or [], "submitted_at": sv.submitted_at}

        return run_idempotent(self.s, actor, client_id, "survey", load,
                              lambda: self._create(actor, data))

    def _create(self, actor: Actor, data: dict):
        if not actor.can(Action.COLLECT):
            raise Forbidden("Only surveyors submit surveys")
        now = datetime.now(UTC)
        if errs := domain.time_problems(data["started_at"], data["submitted_at"], now):
            raise ValidationFailed("Invalid survey times", errs)
        day = loc.local_day(data["started_at"], self.cfg.timezone)

        project = self.repo.project(data["project_id"], lock=True)
        assignment = self.repo.assignment(data["project_id"], actor.user_id) if project else None
        vp = self.repo.version_with_project(data["questionnaire_version_id"])
        version = vp[0] if vp else None
        ctx = domain.SubmitContext(
            project_status=project.status.value if project else None,
            assignment=(assignment.active, assignment.starts_on, assignment.ends_on) if assignment else None,
            version_status=version.status.value if version else None,
            version_project_matches=bool(vp and project and vp[1] == project.id),
            day=day,
        )
        if problems := domain.submit_problems(ctx):
            p = problems[0]
            raise _KIND_ERRORS[p["kind"]](p["issue"], [{"field": p["field"], "issue": p["issue"]}])

        definition = version.definition
        if p := domain.language_problem(data["language"], definition.get("languages"), self.cfg.languages):
            raise ValidationFailed("Invalid language", [{"field": "language", "issue": p}])
        profile = data.get("respondent", {}).get("profile", {}) or {}
        errors = domain.profile_problems(profile, project.respondent_fields)
        errors += [{"field": e["path"], "issue": e["issue"]}
                   for e in validate_answers(definition, data["answers"])]
        if errors:
            raise ValidationFailed("Survey answers are not valid for this questionnaire", errors)

        location = data.get("location")
        point = loc.LatLng(location["lat"], location["lng"]) if location else None
        window = self.repo.trail_window(actor.user_id, data["submitted_at"] - domain.TRAIL_WINDOW,
                                        data["submitted_at"] + domain.TRAIL_WINDOW)
        flags = domain.survey_flags(
            point, bool(location and location.get("mocked")),
            [domain.TrailSample(loc.LatLng(lat, lng), mocked) for lat, lng, mocked in window],
            self.cfg.trail_distance_flag_meters)

        respondent = Respondent(project_id=project.id, profile=profile,
                                code=domain.respondent_code(self.repo.next_respondent_sequence(project.id)))
        self.repo.add(respondent)
        work_day_id = self.repo.work_day_id(actor.user_id, day)
        survey = Survey(
            client_id=data["client_id"], project_id=project.id, questionnaire_version_id=version.id,
            surveyor_id=actor.user_id, respondent_id=respondent.id, work_day_id=work_day_id,
            started_at=data["started_at"], submitted_at=data["submitted_at"], language=data["language"],
            location=geo(point.lat, point.lng) if point else None,
            location_accuracy_m=location.get("accuracy_m") if location else None, flags=flags,
        )
        self.repo.add(survey)
        for key, value in data["answers"].items():
            if value is not None and value != "" and value != []:
                self.s.add(Answer(survey_id=survey.id, question_key=key, value=value))
        if point:
            self.s.add(LocationPoint(
                client_id=derived_client_id(data["client_id"], "survey"), surveyor_id=actor.user_id,
                work_day_id=work_day_id, recorded_at=data["submitted_at"], received_at=now,
                point=geo(point.lat, point.lng), accuracy_m=location.get("accuracy_m"), source="survey",
                mocked=bool(location.get("mocked"))))
        if not version.frozen:
            QuestionnaireService(self.s, self.cfg).mark_frozen(version.id)
        audit.record(self.s, actor, "survey.submit", "survey", survey.id, project_id=project.id,
                     flags=flags)
        self.s.flush()
        return ({"id": survey.id, "client_id": survey.client_id, "respondent_code": respondent.code,
                 "flags": flags, "submitted_at": survey.submitted_at}, survey.id)

    # ---- reads -----------------------------------------------------------
    def list(self, actor: Actor, project_id, surveyor_id, date_from: date | None, date_to: date | None,
             cursor, limit) -> dict:
        if not actor.can(Action.VIEW_ALL_SURVEYS):
            if surveyor_id not in (None, actor.user_id):
                raise Forbidden("Surveyors can list only their own surveys")
            surveyor_id = actor.user_id
        start = loc.day_bounds(date_from, self.cfg.timezone)[0] if date_from else None
        end = loc.day_bounds(date_to, self.cfg.timezone)[1] if date_to else None
        rows, lim = self.repo.list(project_id, surveyor_id, start, end, cursor, limit)
        more = len(rows) > lim
        rows = rows[:lim]
        nxt = encode_cursor(rows[-1][0].submitted_at, rows[-1][0].id) if more and rows else None
        return {"items": [summary_out(r) for r in rows], "next_cursor": nxt}

    def _visible(self, actor: Actor, survey_id: uuid.UUID):
        row = self.repo.get(survey_id)
        if row is None or not domain.may_view(actor, row[0].surveyor_id):
            raise NotFound("Survey not found")
        return row

    def get(self, actor: Actor, survey_id: uuid.UUID) -> dict:
        row = self._visible(actor, survey_id)
        sv = row[0]
        out = summary_out(row)
        recordings = []
        for rec, tr in self.repo.recordings(sv.id):
            recordings.append({
                "id": rec.id, "file_id": rec.file_id, "duration_seconds": rec.duration_seconds,
                "transcript": ({"status": tr.status, "language": tr.language, "segments": tr.segments or [],
                                "text": tr.text or ""} if tr else None)})
        out.update(answers=self.repo.answers(sv.id), questionnaire_version_id=sv.questionnaire_version_id,
                   respondent_profile=row[3] or {}, started_at=sv.started_at,
                   insights_count=self.repo.insights_count(sv.id), recordings=recordings)
        return out

    def delete(self, actor: Actor, survey_id: uuid.UUID) -> None:
        if not domain.may_delete(actor):
            raise Forbidden("Only superroot and admin can delete surveys")
        sv = self.repo.get_by_id_any(survey_id)
        if sv is None or sv.deleted:
            raise NotFound("Survey not found")
        sv.deleted = True
        audit.record(self.s, actor, "survey.delete", "survey", sv.id)
        self.s.commit()

    # ---- dashboard -------------------------------------------------------
    def dashboard(self, actor: Actor) -> dict:
        if not actor.can(Action.VIEW_ALL_SURVEYS):
            raise Forbidden("Only admins see the dashboard")
        now = datetime.now(UTC)
        today = loc.local_day(now, self.cfg.timezone)
        start, end = loc.day_bounds(today, self.cfg.timezone)
        total, today_n, flagged = self.repo.counts(start, end)
        checked_in = len(LocationRepository(self.s).checked_in_surveyor_ids(today))
        return {
            "surveys_today": today_n, "surveys_total": total, "flagged_today": flagged,
            "active_projects": self.repo.active_projects(), "checked_in_now": checked_in,
            "unsynced_rejections": SyncRepository(self.s).count_rejected(now - timedelta(days=7)),
            "by_project": [{"project_id": pid, "name": name, "status": status.value, "target_count": target,
                            "surveys_total": t, "surveys_today": d}
                           for pid, name, status, target, t, d in self.repo.by_project(start, end)],
        }
