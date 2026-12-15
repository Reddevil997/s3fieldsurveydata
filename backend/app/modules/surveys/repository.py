"""Persistence for surveys, respondents and answers, plus the read models for the dashboard."""

import uuid
from datetime import datetime

from sqlalchemy import Integer, case, func, select
from sqlalchemy.orm import Session

from app.core.pagination import paginate
from app.models.identity import User
from app.models.insights import InsightEntry
from app.models.locations import LocationPoint, WorkDay
from app.models.projects import Project, ProjectAssignment, ProjectStatus
from app.models.questionnaires import Questionnaire, QuestionnaireVersion
from app.models.recordings import Recording, Transcript
from app.models.surveys import Answer, Respondent, Survey
from app.modules.locations.repository import lat_of, lng_of


class SurveyRepository:
    def __init__(self, session: Session):
        self.s = session

    # ---- submit ----------------------------------------------------------
    def project(self, project_id: uuid.UUID, lock: bool = False) -> Project | None:
        stmt = select(Project).where(Project.id == project_id, Project.deleted.is_(False))
        if lock:
            stmt = stmt.with_for_update()
        return self.s.scalar(stmt)

    def assignment(self, project_id: uuid.UUID, surveyor_id: uuid.UUID) -> ProjectAssignment | None:
        return self.s.scalar(select(ProjectAssignment).where(
            ProjectAssignment.project_id == project_id, ProjectAssignment.surveyor_id == surveyor_id))

    def version_with_project(self, version_id: uuid.UUID):
        """(QuestionnaireVersion, project_id) or None."""
        row = self.s.execute(
            select(QuestionnaireVersion, Questionnaire.project_id)
            .join(Questionnaire, Questionnaire.id == QuestionnaireVersion.questionnaire_id)
            .where(QuestionnaireVersion.id == version_id)
        ).first()
        return (row[0], row[1]) if row else None

    def next_respondent_sequence(self, project_id: uuid.UUID) -> int:
        """Caller must hold the project row lock so codes are assigned without gaps or races."""
        n = self.s.scalar(select(func.count()).select_from(Respondent)
                          .where(Respondent.project_id == project_id)) or 0
        return n + 1

    def trail_window(self, surveyor_id: uuid.UUID, start: datetime, end: datetime):
        """Trail points (excluding survey pins) within a window: (lat, lng, mocked)."""
        return self.s.execute(
            select(lat_of(LocationPoint.point), lng_of(LocationPoint.point), LocationPoint.mocked)
            .where(LocationPoint.surveyor_id == surveyor_id, LocationPoint.source != "survey",
                   LocationPoint.recorded_at >= start, LocationPoint.recorded_at <= end)
        ).all()

    def work_day_id(self, surveyor_id: uuid.UUID, day) -> uuid.UUID | None:
        return self.s.scalar(select(WorkDay.id).where(WorkDay.surveyor_id == surveyor_id,
                                                      WorkDay.day == day))

    def add(self, obj) -> None:
        self.s.add(obj)
        self.s.flush()

    # ---- reads -----------------------------------------------------------
    def _summary_stmt(self):
        return (
            select(Survey, User.full_name, Respondent.code, Respondent.profile,
                   lat_of(Survey.location).label("lat"), lng_of(Survey.location).label("lng"))
            .join(User, User.id == Survey.surveyor_id)
            .join(Respondent, Respondent.id == Survey.respondent_id)
            .where(Survey.deleted.is_(False))
        )

    def get(self, survey_id: uuid.UUID):
        return self.s.execute(self._summary_stmt().where(Survey.id == survey_id)).first()

    def get_by_id_any(self, survey_id: uuid.UUID) -> Survey | None:
        return self.s.get(Survey, survey_id)

    def list(self, project_id, surveyor_id, start: datetime | None, end: datetime | None, cursor, limit):
        stmt = self._summary_stmt()
        if project_id:
            stmt = stmt.where(Survey.project_id == project_id)
        if surveyor_id:
            stmt = stmt.where(Survey.surveyor_id == surveyor_id)
        if start:
            stmt = stmt.where(Survey.submitted_at >= start)
        if end:
            stmt = stmt.where(Survey.submitted_at < end)
        stmt, lim = paginate(stmt, Survey.submitted_at, Survey.id, cursor, limit)
        return self.s.execute(stmt).all(), lim

    def answers(self, survey_id: uuid.UUID) -> dict:
        return dict(self.s.execute(select(Answer.question_key, Answer.value)
                                   .where(Answer.survey_id == survey_id)).all())

    def insights_count(self, survey_id: uuid.UUID) -> int:
        return self.s.scalar(select(func.count()).select_from(InsightEntry).where(
            InsightEntry.survey_id == survey_id, InsightEntry.deleted.is_(False))) or 0

    def recordings(self, survey_id: uuid.UUID):
        return self.s.execute(
            select(Recording, Transcript)
            .outerjoin(Transcript, Transcript.recording_id == Recording.id)
            .where(Recording.survey_id == survey_id).order_by(Recording.created_at)
        ).all()

    # ---- dashboard -------------------------------------------------------
    def counts(self, today_start: datetime, today_end: datetime) -> tuple[int, int, int]:
        is_today = (Survey.submitted_at >= today_start) & (Survey.submitted_at < today_end)
        row = self.s.execute(
            select(func.count(),
                   func.coalesce(func.sum(case((is_today, 1), else_=0)), 0),
                   func.coalesce(func.sum(case((is_today & (func.jsonb_array_length(Survey.flags) > 0), 1),
                                               else_=0)), 0))
            .where(Survey.deleted.is_(False))
        ).one()
        return int(row[0]), int(row[1]), int(row[2])

    def by_project(self, today_start: datetime, today_end: datetime):
        is_today = (Survey.submitted_at >= today_start) & (Survey.submitted_at < today_end)
        counts = (
            select(Survey.project_id.label("pid"), func.count().label("total"),
                   func.sum(case((is_today, 1), else_=0)).cast(Integer).label("today"))
            .where(Survey.deleted.is_(False)).group_by(Survey.project_id).subquery()
        )
        return self.s.execute(
            select(Project.id, Project.name, Project.status, Project.target_count,
                   func.coalesce(counts.c.total, 0), func.coalesce(counts.c.today, 0))
            .outerjoin(counts, counts.c.pid == Project.id)
            .where(Project.deleted.is_(False), Project.status != ProjectStatus.CLOSED)
            .order_by(Project.name)
        ).all()

    def active_projects(self) -> int:
        return self.s.scalar(select(func.count()).select_from(Project).where(
            Project.deleted.is_(False), Project.status == ProjectStatus.ACTIVE)) or 0
