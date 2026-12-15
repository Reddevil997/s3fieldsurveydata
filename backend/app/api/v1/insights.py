import uuid

from fastapi import APIRouter, Response, status

from app.core.deps import ActorDep, SessionDep, SettingsDep
from app.modules.insights import schemas as s
from app.modules.insights.service import InsightsService

router = APIRouter(tags=["insights"])


@router.get("/surveys/{survey_id}/insights", response_model=list[s.EntryOut])
def list_insights(survey_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return InsightsService(session, settings).list_entries(actor, survey_id)


@router.post("/surveys/{survey_id}/insights", response_model=s.EntryOut,
             status_code=status.HTTP_201_CREATED)
def create_insight(survey_id: uuid.UUID, body: s.CreateEntryRequest, response: Response,
                   actor: ActorDep, session: SessionDep, settings: SettingsDep):
    out, created = InsightsService(session, settings).create_entry(actor, survey_id, body.model_dump())
    if not created:
        response.status_code = status.HTTP_200_OK
    return out


@router.patch("/insights/{entry_id}", response_model=s.EntryOut)
def edit_insight(entry_id: uuid.UUID, body: s.EditEntryRequest, actor: ActorDep,
                 session: SessionDep, settings: SettingsDep):
    return InsightsService(session, settings).edit_entry(actor, entry_id, body.text)


@router.delete("/insights/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_insight(entry_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    InsightsService(session, settings).delete_entry(actor, entry_id)


@router.get("/insights/{entry_id}/revisions", response_model=list[s.RevisionOut])
def insight_revisions(entry_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return InsightsService(session, settings).revisions(actor, entry_id)


@router.post("/insights/{entry_id}/attachments", response_model=s.AttachmentOut,
             status_code=status.HTTP_201_CREATED)
def add_attachment(entry_id: uuid.UUID, body: s.AttachmentIn, response: Response, actor: ActorDep,
                   session: SessionDep, settings: SettingsDep):
    out, created = InsightsService(session, settings).add_attachment(actor, entry_id, body.model_dump())
    if not created:
        response.status_code = status.HTTP_200_OK
    return out


@router.delete("/attachments/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_attachment(attachment_id: uuid.UUID, actor: ActorDep, session: SessionDep,
                      settings: SettingsDep):
    InsightsService(session, settings).remove_attachment(actor, attachment_id)
