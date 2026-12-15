import uuid

from fastapi import APIRouter, status

from app.core.deps import ActorDep, SessionDep, SettingsDep
from app.core.pagination import Page
from app.modules.questionnaires import schemas as s
from app.modules.questionnaires.service import QuestionnaireService

router = APIRouter(tags=["questionnaires"])


@router.post("/questionnaires/validate", response_model=s.ValidateResponse)
def validate(body: s.ValidateRequest, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return QuestionnaireService(session, settings).validate(actor, body.definition)


@router.get("/projects/{project_id}/questionnaires", response_model=Page[s.QuestionnaireOut])
def list_questionnaires(project_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep,
                        cursor: str | None = None, limit: int = 50):
    return QuestionnaireService(session, settings).list_for_project(actor, project_id, cursor, limit)


@router.post("/projects/{project_id}/questionnaires", response_model=s.QuestionnaireDetail,
             status_code=status.HTTP_201_CREATED)
def create_questionnaire(project_id: uuid.UUID, body: s.QuestionnaireCreate, actor: ActorDep,
                         session: SessionDep, settings: SettingsDep):
    return QuestionnaireService(session, settings).create(actor, project_id, body.model_dump())


@router.get("/projects/{project_id}/active-questionnaire", response_model=s.VersionOut)
def active_questionnaire(project_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return QuestionnaireService(session, settings).active_for_project(actor, project_id)


@router.get("/questionnaires/{questionnaire_id}", response_model=s.QuestionnaireDetail)
def get_questionnaire(questionnaire_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return QuestionnaireService(session, settings).get(actor, questionnaire_id)


@router.post("/questionnaires/{questionnaire_id}/versions", response_model=s.VersionOut,
             status_code=status.HTTP_201_CREATED)
def new_version(questionnaire_id: uuid.UUID, body: s.VersionCreate, actor: ActorDep, session: SessionDep,
                settings: SettingsDep):
    return QuestionnaireService(session, settings).new_version(actor, questionnaire_id, body.model_dump())


@router.get("/questionnaire-versions/{version_id}", response_model=s.VersionOut)
def get_version(version_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return QuestionnaireService(session, settings).get_version(actor, version_id)


@router.put("/questionnaire-versions/{version_id}", response_model=s.VersionOut)
def edit_version(version_id: uuid.UUID, body: s.VersionEdit, actor: ActorDep, session: SessionDep,
                 settings: SettingsDep):
    return QuestionnaireService(session, settings).edit_version(actor, version_id, body.model_dump())


@router.post("/questionnaire-versions/{version_id}/submit", response_model=s.VersionOut)
def submit_version(version_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return QuestionnaireService(session, settings).submit(actor, version_id)


@router.post("/questionnaire-versions/{version_id}/approve", response_model=s.VersionOut)
def approve_version(version_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return QuestionnaireService(session, settings).approve(actor, version_id)


@router.post("/questionnaire-versions/{version_id}/reject", response_model=s.VersionOut)
def reject_version(version_id: uuid.UUID, body: s.RejectRequest, actor: ActorDep, session: SessionDep,
                   settings: SettingsDep):
    return QuestionnaireService(session, settings).reject(actor, version_id, body.reason)
