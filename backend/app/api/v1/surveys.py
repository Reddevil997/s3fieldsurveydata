import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.core.deps import ActorDep, SessionDep, SettingsDep
from app.core.pagination import Page
from app.modules.surveys import schemas as s
from app.modules.surveys.service import SurveyService

router = APIRouter(tags=["surveys"])


@router.post("/surveys", response_model=s.SubmitSurveyResponse, status_code=status.HTTP_201_CREATED)
def submit_survey(body: s.SubmitSurveyRequest, response: Response, actor: ActorDep, session: SessionDep,
                  settings: SettingsDep):
    out, created = SurveyService(session, settings).submit(actor, body.model_dump())
    if not created:
        response.status_code = status.HTTP_200_OK
    return out


@router.get("/surveys", response_model=Page[s.SurveySummary])
def list_surveys(actor: ActorDep, session: SessionDep, settings: SettingsDep,
                 project_id: uuid.UUID | None = None, surveyor_id: uuid.UUID | None = None,
                 date_from: Annotated[date | None, Query(alias="from")] = None,
                 date_to: Annotated[date | None, Query(alias="to")] = None,
                 cursor: str | None = None, limit: int = 50):
    return SurveyService(session, settings).list(actor, project_id, surveyor_id, date_from, date_to,
                                                 cursor, limit)


@router.get("/surveys/{survey_id}", response_model=s.SurveyDetail)
def get_survey(survey_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return SurveyService(session, settings).get(actor, survey_id)


@router.delete("/surveys/{survey_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_survey(survey_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    SurveyService(session, settings).delete(actor, survey_id)
