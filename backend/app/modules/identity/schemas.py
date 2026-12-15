import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

RoleName = Literal["superroot", "admin", "assistant_admin", "surveyor"]
Lang = Literal["en", "hi", "te"]


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class UserOut(BaseModel):
    id: uuid.UUID
    username: str
    full_name: str
    phone: str | None
    role: RoleName
    status: Literal["active", "deactivated", "deleted"]
    must_change_password: bool
    preferred_language: Lang
    created_at: datetime


class LoginResponse(BaseModel):
    token: str
    expires_at: datetime
    user: UserOut
    allowed_actions: list[str]


class MeResponse(BaseModel):
    user: UserOut
    allowed_actions: list[str]


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=1, max_length=256)


class CreateUserRequest(BaseModel):
    username: str = Field(max_length=64)
    full_name: str = Field(min_length=1, max_length=200)
    phone: str | None = Field(default=None, max_length=32)
    role: RoleName = "surveyor"
    password: str = Field(max_length=256)
    preferred_language: Lang = "en"


class UpdateUserRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    phone: str | None = Field(default=None, max_length=32)
    preferred_language: Lang | None = None


class ResetPasswordRequest(BaseModel):
    new_password: str = Field(max_length=256)
