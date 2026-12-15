import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class CreateImpressionRequest(BaseModel):
    project_id: uuid.UUID
    survey_id: uuid.UUID | None = None
    scope: Literal["survey", "project"]
    summary: str = Field(min_length=1, max_length=20000)
    structured: dict[str, Any] | None = None


class PersonOut(BaseModel):
    id: uuid.UUID
    full_name: str


class ImpressionOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    survey_id: uuid.UUID | None
    scope: Literal["survey", "project"]
    summary: str
    structured: dict[str, Any]
    created_by: PersonOut | None
    via: str
    reviewed_by: PersonOut | None
    reviewed_at: datetime | None
    created_at: datetime
