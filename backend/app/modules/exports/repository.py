import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.identity import User
from app.models.projects import Project
from app.models.questionnaires import QuestionnaireVersion
from app.models.surveys import Answer, Respondent, Survey
from app.modules.locations.repository import lat_of, lng_of


class ExportRepository:
    def __init__(self, session: Session):
        self.s = session

    def project(self, project_id: uuid.UUID) -> Project | None:
        return self.s.scalar(select(Project).where(Project.id == project_id, Project.deleted.is_(False)))

    def surveys(self, project_id: uuid.UUID, start: datetime | None, end: datetime | None) -> list[dict]:
        stmt = (
            select(Survey, User.username, User.full_name, Respondent.code, Respondent.profile,
                   QuestionnaireVersion.version, lat_of(Survey.location), lng_of(Survey.location))
            .join(User, User.id == Survey.surveyor_id)
            .join(Respondent, Respondent.id == Survey.respondent_id)
            .join(QuestionnaireVersion, QuestionnaireVersion.id == Survey.questionnaire_version_id)
            .where(Survey.project_id == project_id, Survey.deleted.is_(False))
            .order_by(Survey.submitted_at, Survey.id)
        )
        if start:
            stmt = stmt.where(Survey.submitted_at >= start)
        if end:
            stmt = stmt.where(Survey.submitted_at < end)
        rows = self.s.execute(stmt).all()
        answers: dict[uuid.UUID, dict] = {}
        ids = [r[0].id for r in rows]
        for i in range(0, len(ids), 1000):
            for sid, key, value in self.s.execute(
                    select(Answer.survey_id, Answer.question_key, Answer.value)
                    .where(Answer.survey_id.in_(ids[i:i + 1000]))):
                answers.setdefault(sid, {})[key] = value
        return [{
            "survey_id": sv.id, "respondent_code": code, "surveyor_username": username,
            "surveyor_name": full_name, "started_at": sv.started_at, "submitted_at": sv.submitted_at,
            "language": sv.language, "questionnaire_version": version, "lat": lat, "lng": lng,
            "accuracy_m": sv.location_accuracy_m, "flags": sv.flags or [], "profile": profile or {},
            "answers": answers.get(sv.id, {}), "version_id": sv.questionnaire_version_id,
        } for sv, username, full_name, code, profile, version, lat, lng in rows]

    def definitions(self, version_ids: list[uuid.UUID]) -> list[dict]:
        if not version_ids:
            return []
        rows = self.s.execute(
            select(QuestionnaireVersion.definition).where(QuestionnaireVersion.id.in_(version_ids))
            .order_by(QuestionnaireVersion.created_at.desc())
        ).all()
        return [r[0] for r in rows]
