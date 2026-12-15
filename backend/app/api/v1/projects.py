import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.deps import ActorDep, SessionDep, SettingsDep
from app.core.pagination import Page
from app.modules.projects import schemas as s
from app.modules.projects.service import ProjectService

router = APIRouter(tags=["projects"])


@router.get("/projects", response_model=Page[s.ProjectOut])
def list_projects(actor: ActorDep, session: SessionDep, settings: SettingsDep,
                  status_: Annotated[s.ProjectStatusName | None, Query(alias="status")] = None,
                  q: str | None = None, cursor: str | None = None, limit: int = 50):
    return ProjectService(session, settings).list_projects(actor, status_, q, cursor, limit)


@router.post("/projects", response_model=s.ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(body: s.ProjectCreate, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return ProjectService(session, settings).create_project(actor, body.model_dump())


@router.get("/projects/{project_id}", response_model=s.ProjectOut)
def get_project(project_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return ProjectService(session, settings).get_project(actor, project_id)


@router.patch("/projects/{project_id}", response_model=s.ProjectOut)
def update_project(project_id: uuid.UUID, body: s.ProjectUpdate, actor: ActorDep, session: SessionDep,
                   settings: SettingsDep):
    return ProjectService(session, settings).update_project(actor, project_id, body.model_dump(exclude_unset=True))


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    ProjectService(session, settings).delete_project(actor, project_id)


@router.get("/projects/{project_id}/stats", response_model=s.ProjectStats)
def project_stats(project_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return ProjectService(session, settings).stats(actor, project_id)


@router.get("/projects/{project_id}/assignments", response_model=Page[s.AssignmentOut])
def list_assignments(project_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep,
                     cursor: str | None = None, limit: int = 50):
    return ProjectService(session, settings).list_assignments(actor, project_id, cursor, limit)


@router.post("/projects/{project_id}/assignments", response_model=Page[s.AssignmentOut])
def assign(project_id: uuid.UUID, body: s.AssignRequest, actor: ActorDep, session: SessionDep,
           settings: SettingsDep):
    return ProjectService(session, settings).assign(actor, project_id, body.surveyor_ids, body.starts_on,
                                                    body.ends_on)


@router.delete("/projects/{project_id}/assignments/{surveyor_id}", status_code=status.HTTP_204_NO_CONTENT)
def unassign(project_id: uuid.UUID, surveyor_id: uuid.UUID, actor: ActorDep, session: SessionDep,
             settings: SettingsDep):
    ProjectService(session, settings).unassign(actor, project_id, surveyor_id)


@router.get("/surveyors/{surveyor_id}/projects", response_model=Page[s.ProjectOut])
def surveyor_projects(surveyor_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep,
                      cursor: str | None = None, limit: int = 50):
    return ProjectService(session, settings).surveyor_projects(actor, surveyor_id, cursor, limit)


@router.get("/projects/{project_id}/documents", response_model=Page[s.DocumentOut])
def list_documents(project_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep,
                   tag: str | None = None, cursor: str | None = None, limit: int = 50):
    return ProjectService(session, settings).list_documents(actor, project_id, tag, cursor, limit)


@router.post("/projects/{project_id}/documents", response_model=s.DocumentOut,
             status_code=status.HTTP_201_CREATED)
def add_document(project_id: uuid.UUID, body: s.DocumentCreate, actor: ActorDep, session: SessionDep,
                 settings: SettingsDep):
    return ProjectService(session, settings).add_document(actor, project_id, body.model_dump())


@router.patch("/documents/{document_id}", response_model=s.DocumentOut)
def update_document(document_id: uuid.UUID, body: s.DocumentUpdate, actor: ActorDep, session: SessionDep,
                    settings: SettingsDep):
    return ProjectService(session, settings).update_document(actor, document_id,
                                                             body.model_dump(exclude_unset=True))


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    ProjectService(session, settings).delete_document(actor, document_id)
