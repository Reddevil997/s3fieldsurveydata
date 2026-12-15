"""Create a survey row directly (the surveys API belongs to another workstream)."""

import uuid
from datetime import UTC, datetime

from app.models import Project, Questionnaire, QuestionnaireVersion, Respondent, Survey


def make_survey(db, surveyor, admin, language="te", project=None) -> Survey:
    if project is None:
        project = Project(name="P", created_by_id=admin.id, status="active")
        db.add(project)
        db.flush()
    q = Questionnaire(project_id=project.id, title="Q", created_by_id=admin.id)
    db.add(q)
    db.flush()
    v = QuestionnaireVersion(questionnaire_id=q.id, version=1, definition={}, status="approved",
                             created_by_id=admin.id)
    r = Respondent(project_id=project.id, code=f"R-{uuid.uuid4().hex[:6]}")
    db.add_all([v, r])
    db.flush()
    now = datetime.now(UTC)
    sv = Survey(client_id=uuid.uuid4(), project_id=project.id, questionnaire_version_id=v.id,
                surveyor_id=surveyor.id, respondent_id=r.id, started_at=now, submitted_at=now,
                language=language)
    db.add(sv)
    db.commit()
    return sv
