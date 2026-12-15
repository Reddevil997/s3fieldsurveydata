"""Helpers for surveys/locations integration tests: build projects, assignments and approved
questionnaire versions directly in the database (the projects workflows have their own tests)."""

import uuid
from datetime import UTC, datetime, timedelta

from app.models.projects import Project, ProjectAssignment, ProjectStatus
from app.models.questionnaires import Questionnaire, QuestionnaireVersion, VersionStatus

DEFINITION = {
    "schema": 1,
    "languages": ["en", "te", "hi"],
    "sections": [{
        "key": "intro", "title": {"en": "About you"},
        "questions": [
            {"key": "uses_product", "type": "single_choice", "text": {"en": "Do you use X?"},
            "required": True, "options": [{"value": "yes", "label": {"en": "Yes"}},
                                          {"value": "no", "label": {"en": "No"}}]},
            {"key": "how_often", "type": "single_choice", "text": {"en": "How often?"}, "required": True,
             "options": [{"value": "daily", "label": {"en": "Daily"}},
                         {"value": "weekly", "label": {"en": "Weekly"}}],
             "show_if": {"question": "uses_product", "op": "equals", "value": "yes"}},
            {"key": "comment", "type": "short_text", "text": {"en": "Anything else?"}},
        ],
    }],
}


def make_project(db, admin_id, status=ProjectStatus.ACTIVE, fields=("age", "area"), name="Tea study"):
    p = Project(name=name, status=status, respondent_fields=list(fields), created_by_id=admin_id,
                target_count=10)
    db.add(p)
    db.flush()
    return p


def assign(db, project, surveyor_id, admin_id, active=True, starts_on=None, ends_on=None):
    a = ProjectAssignment(project_id=project.id, surveyor_id=surveyor_id, assigned_by_id=admin_id,
                          active=active, starts_on=starts_on, ends_on=ends_on)
    db.add(a)
    db.flush()
    return a


def make_version(db, project, admin_id, status=VersionStatus.APPROVED, definition=None, version=1,
                 questionnaire=None):
    q = questionnaire or Questionnaire(project_id=project.id, title="Q", created_by_id=admin_id)
    if questionnaire is None:
        db.add(q)
        db.flush()
    v = QuestionnaireVersion(questionnaire_id=q.id, version=version, definition=definition or DEFINITION,
                             status=status, created_by_id=admin_id)
    db.add(v)
    db.flush()
    return v


def setup_field(db, make_user):
    """Admin, surveyor, active project with the surveyor assigned and an approved version."""
    admin, admin_tok = make_user("admin")
    sv, sv_tok = make_user("surveyor")
    project = make_project(db, admin.id)
    assign(db, project, sv.id, admin.id)
    version = make_version(db, project, admin.id)
    db.commit()
    return {"admin": admin, "admin_tok": admin_tok, "sv": sv, "sv_tok": sv_tok, "project": project,
            "version": version}


def now_iso(delta_minutes: float = 0) -> str:
    return (datetime.now(UTC) + timedelta(minutes=delta_minutes)).isoformat()


def survey_body(f, **over):
    body = {
        "client_id": str(uuid.uuid4()), "project_id": str(f["project"].id),
        "questionnaire_version_id": str(f["version"].id),
        "respondent": {"profile": {"age": "34", "area": "Ameerpet"}},
        "answers": {"uses_product": "yes", "how_often": "daily"},
        "started_at": now_iso(-10), "submitted_at": now_iso(-1), "language": "te",
        "location": {"lat": 17.4375, "lng": 78.4482, "accuracy_m": 12},
    }
    body.update(over)
    return body
