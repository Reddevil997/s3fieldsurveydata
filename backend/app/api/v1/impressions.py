import uuid

from fastapi import APIRouter, status

from app.core.deps import ActorDep, SessionDep, SettingsDep
from app.core.pagination import Page
from app.modules.impressions import schemas as s
from app.modules.impressions.service import ImpressionsService

router = APIRouter(tags=["impressions"])


@router.get("/impressions", response_model=Page[s.ImpressionOut])
def list_impressions(actor: ActorDep, session: SessionDep, settings: SettingsDep,
                     project_id: uuid.UUID | None = None, survey_id: uuid.UUID | None = None,
                     reviewed: bool | None = None, cursor: str | None = None, limit: int = 50):
    return ImpressionsService(session, settings).list(actor, project_id, survey_id, reviewed, cursor, limit)


@router.post("/impressions", response_model=s.ImpressionOut, status_code=status.HTTP_201_CREATED)
def create_impression(body: s.CreateImpressionRequest, actor: ActorDep, session: SessionDep,
                      settings: SettingsDep):
    return ImpressionsService(session, settings).create(actor, body.model_dump())


@router.get("/impressions/{impression_id}", response_model=s.ImpressionOut)
def get_impression(impression_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return ImpressionsService(session, settings).get(actor, impression_id)


@router.post("/impressions/{impression_id}/review", response_model=s.ImpressionOut)
def review_impression(impression_id: uuid.UUID, actor: ActorDep, session: SessionDep,
                      settings: SettingsDep):
    return ImpressionsService(session, settings).review(actor, impression_id)
