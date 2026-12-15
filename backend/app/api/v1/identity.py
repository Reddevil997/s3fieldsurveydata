import uuid
from typing import Literal

from fastapi import APIRouter, Query, status

from app.core.deps import ActorDep, SessionDep, SettingsDep, TokenDep
from app.core.pagination import Page
from app.modules.identity import schemas as s
from app.modules.identity.service import IdentityService

router = APIRouter(tags=["identity"])


@router.post("/auth/login", response_model=s.LoginResponse)
def login(body: s.LoginRequest, session: SessionDep, settings: SettingsDep):
    return IdentityService(session, settings).login(body.username, body.password)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(token: TokenDep, session: SessionDep, settings: SettingsDep):
    IdentityService(session, settings).logout(token)


@router.get("/auth/me", response_model=s.MeResponse)
def me(actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return IdentityService(session, settings).me(actor)


@router.post("/auth/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(body: s.ChangePasswordRequest, actor: ActorDep, session: SessionDep,
                    settings: SettingsDep):
    IdentityService(session, settings).change_password(actor, body.current_password,
                                                       body.new_password)


@router.get("/users", response_model=Page[s.UserOut])
def list_users(actor: ActorDep, session: SessionDep, settings: SettingsDep,
               role: s.RoleName | None = None,
               status_: Literal["active", "deactivated"] | None = Query(None, alias="status"),
               q: str | None = None, cursor: str | None = None, limit: int = 50):
    return IdentityService(session, settings).list_users(actor, role, status_, q, cursor, limit)


@router.post("/users", response_model=s.UserOut, status_code=status.HTTP_201_CREATED)
def create_user(body: s.CreateUserRequest, actor: ActorDep, session: SessionDep,
                settings: SettingsDep):
    return IdentityService(session, settings).create_user(actor, body.model_dump())


@router.get("/users/{user_id}", response_model=s.UserOut)
def get_user(user_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return IdentityService(session, settings).get_user(actor, user_id)


@router.patch("/users/{user_id}", response_model=s.UserOut)
def update_user(user_id: uuid.UUID, body: s.UpdateUserRequest, actor: ActorDep,
                session: SessionDep, settings: SettingsDep):
    return IdentityService(session, settings).update_user(
        actor, user_id, body.model_dump(exclude_unset=True))


@router.post("/users/{user_id}/deactivate", response_model=s.UserOut)
def deactivate(user_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return IdentityService(session, settings).set_status(actor, user_id, False)


@router.post("/users/{user_id}/activate", response_model=s.UserOut)
def activate(user_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    return IdentityService(session, settings).set_status(actor, user_id, True)


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: uuid.UUID, actor: ActorDep, session: SessionDep, settings: SettingsDep):
    IdentityService(session, settings).delete_user(actor, user_id)


@router.post("/users/{user_id}/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(user_id: uuid.UUID, body: s.ResetPasswordRequest, actor: ActorDep,
                   session: SessionDep, settings: SettingsDep):
    IdentityService(session, settings).reset_password(actor, user_id, body.new_password)
