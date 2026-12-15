import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.pagination import paginate
from app.models.questionnaires import Questionnaire, QuestionnaireVersion, VersionStatus


class QuestionnaireRepository:
    def __init__(self, session: Session):
        self.s = session

    def add(self, obj):
        self.s.add(obj)
        self.s.flush()
        return obj

    def get(self, questionnaire_id: uuid.UUID) -> Questionnaire | None:
        return self.s.get(Questionnaire, questionnaire_id)

    def version(self, version_id: uuid.UUID, lock: bool = False) -> QuestionnaireVersion | None:
        if lock:
            return self.s.scalar(select(QuestionnaireVersion)
                                 .where(QuestionnaireVersion.id == version_id).with_for_update())
        return self.s.get(QuestionnaireVersion, version_id)

    def list_questionnaires(self, project_id: uuid.UUID, cursor, limit):
        stmt = select(Questionnaire).where(Questionnaire.project_id == project_id)
        stmt, lim = paginate(stmt, Questionnaire.created_at, Questionnaire.id, cursor, limit)
        return list(self.s.scalars(stmt)), lim

    def versions(self, questionnaire_ids: list[uuid.UUID]) -> list[QuestionnaireVersion]:
        if not questionnaire_ids:
            return []
        return list(self.s.scalars(
            select(QuestionnaireVersion)
            .where(QuestionnaireVersion.questionnaire_id.in_(questionnaire_ids))
            .order_by(QuestionnaireVersion.questionnaire_id, QuestionnaireVersion.version)))

    def next_version_number(self, questionnaire_id: uuid.UUID) -> int:
        # Lock the parent row so two concurrent "new version" calls cannot pick the same number.
        self.s.execute(select(Questionnaire.id).where(Questionnaire.id == questionnaire_id).with_for_update())
        n = self.s.scalar(select(func.max(QuestionnaireVersion.version))
                          .where(QuestionnaireVersion.questionnaire_id == questionnaire_id))
        return (n or 0) + 1

    def approved_in_project(self, project_id: uuid.UUID, lock: bool = False) -> list[QuestionnaireVersion]:
        stmt = (select(QuestionnaireVersion)
                .join(Questionnaire, Questionnaire.id == QuestionnaireVersion.questionnaire_id)
                .where(Questionnaire.project_id == project_id,
                       QuestionnaireVersion.status == VersionStatus.APPROVED)
                .order_by(QuestionnaireVersion.approved_at.desc()))
        if lock:
            stmt = stmt.with_for_update(of=QuestionnaireVersion)
        return list(self.s.scalars(stmt))

    def set_frozen(self, version_id: uuid.UUID) -> None:
        self.s.execute(update(QuestionnaireVersion).where(QuestionnaireVersion.id == version_id,
                                                          QuestionnaireVersion.frozen.is_(False))
                       .values(frozen=True))
