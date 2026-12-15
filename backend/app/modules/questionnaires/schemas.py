import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

Source = Literal["manual", "claude"]
StatusName = Literal["draft", "pending_approval", "approved", "retired"]


class QuestionnaireCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    definition: dict[str, Any]
    source: Source | None = None
    notes: str = Field(default="", max_length=5_000)


class VersionCreate(BaseModel):
    definition: dict[str, Any]
    notes: str = Field(default="", max_length=5_000)
    source: Source | None = None


class VersionEdit(BaseModel):
    definition: dict[str, Any]
    notes: str | None = Field(default=None, max_length=5_000)


class RejectRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=2_000)


class ValidateRequest(BaseModel):
    definition: Any


class ValidationError(BaseModel):
    path: str
    issue: str


class ValidateResponse(BaseModel):
    valid: bool
    errors: list[ValidationError]


class VersionSummary(BaseModel):
    id: uuid.UUID
    version: int
    status: StatusName
    source: Source
    frozen: bool
    created_at: datetime
    approved_at: datetime | None


class VersionOut(BaseModel):
    id: uuid.UUID
    questionnaire_id: uuid.UUID
    project_id: uuid.UUID
    version: int
    definition: dict[str, Any]
    status: StatusName
    source: Source
    notes: str
    created_by: uuid.UUID
    created_at: datetime
    approved_by: uuid.UUID | None
    approved_at: datetime | None
    frozen: bool


class QuestionnaireOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    title: str
    created_at: datetime
    latest_version: VersionSummary | None
    approved_version: VersionSummary | None


class QuestionnaireDetail(QuestionnaireOut):
    versions: list[VersionOut]
