from fastapi import APIRouter
from pydantic import BaseModel

from app.core.deps import ActorDep, SettingsDep

router = APIRouter(tags=["system"])


class ClientConfig(BaseModel):
    location_interval_seconds: int
    live_position_refresh_seconds: int
    auto_checkout_hour_local: int
    timezone: str
    max_upload_bytes: int
    recording_max_upload_bytes: int
    upload_chunk_bytes: int
    languages: list[str]


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/config", response_model=ClientConfig)
def client_config(actor: ActorDep, settings: SettingsDep):
    """Business configuration the thin client needs. Clients must not hardcode these values."""
    return settings.model_dump()
