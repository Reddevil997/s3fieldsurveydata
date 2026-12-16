"""FastAPI dependencies shared by every router (transport concerns only)."""

from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_session
from app.core.errors import Unauthenticated
from app.modules.identity.domain import Actor
from app.modules.identity.service import IdentityService
from app.modules.settings.service import effective_settings

SessionDep = Annotated[Session, Depends(get_session)]


def current_settings(session: SessionDep) -> Settings:
    """Settings in force for this request: .env values plus Superroot's overrides in the database."""
    return effective_settings(session, get_settings())


SettingsDep = Annotated[Settings, Depends(current_settings)]


def bearer_token(authorization: Annotated[str | None, Header()] = None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise Unauthenticated("Missing bearer token")
    return authorization.split(" ", 1)[1].strip()


def current_actor(
    session: SessionDep, settings: SettingsDep, token: Annotated[str, Depends(bearer_token)]
) -> Actor:
    return IdentityService(session, settings).authenticate(token)


ActorDep = Annotated[Actor, Depends(current_actor)]
TokenDep = Annotated[str, Depends(bearer_token)]
