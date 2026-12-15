from fastapi import APIRouter

from app.core.deps import ActorDep, SessionDep, SettingsDep
from app.modules.surveys import schemas as s
from app.modules.surveys.service import SurveyService

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard", response_model=s.DashboardOut)
def dashboard(actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return SurveyService(session, settings).dashboard(actor)
