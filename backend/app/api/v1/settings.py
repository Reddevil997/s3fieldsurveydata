from fastapi import APIRouter

from app.core.config import get_settings
from app.core.deps import ActorDep, SessionDep
from app.modules.settings import schemas as s
from app.modules.settings.service import SettingsService

router = APIRouter(tags=["settings"])


@router.get("/settings", response_model=s.SettingsOut)
def get_settings_view(actor: ActorDep, session: SessionDep):
    return SettingsService(session, get_settings()).get(actor)


@router.patch("/settings", response_model=s.SettingsOut)
def update_settings(body: s.SettingsUpdate, actor: ActorDep, session: SessionDep):
    return SettingsService(session, get_settings()).update(actor, body.changes)
