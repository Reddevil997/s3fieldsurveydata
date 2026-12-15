import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

ProjectStatusName = Literal["draft", "active", "closed"]


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    brief: str = Field(default="", max_length=20_000)
    target_audience: str = Field(default="", max_length=5_000)
    goals: str = Field(default="", max_length=10_000)
    target_count: int = Field(default=0, ge=0, le=1_000_000)
    respondent_fields: list[str] = Field(default_factory=list)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    brief: str | None = Field(default=None, max_length=20_000)
    target_audience: str | None = Field(default=None, max_length=5_000)
    goals: str | None = Field(default=None, max_length=10_000)
    target_count: int | None = Field(default=None, ge=0, le=1_000_000)
    respondent_fields: list[str] | None = None
    status: ProjectStatusName | None = None


class ProjectOut(BaseModel):
    id: uuid.UUID
    name: str
    brief: str
    target_audience: str
    goals: str
    target_count: int
    respondent_fields: list[str]
    status: ProjectStatusName
    created_by_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class SurveyorCount(BaseModel):
    surveyor_id: uuid.UUID
    full_name: str
    count: int


class ProjectStats(BaseModel):
    surveys_total: int
    surveys_today: int
    target_count: int
    by_surveyor: list[SurveyorCount]


class SurveyorRef(BaseModel):
    id: uuid.UUID
    full_name: str
    username: str


class AssignmentOut(BaseModel):
    id: uuid.UUID
    surveyor: SurveyorRef
    starts_on: date | None
    ends_on: date | None
    active: bool


class AssignRequest(BaseModel):
    surveyor_ids: list[uuid.UUID] = Field(min_length=1, max_length=500)
    starts_on: date | None = None
    ends_on: date | None = None


class FileRef(BaseModel):
    id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int


class DocumentOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    title: str
    tags: list[str]
    file: FileRef
    created_at: datetime


class DocumentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    tags: list[str] = Field(default_factory=list)
    file_id: uuid.UUID


class DocumentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    tags: list[str] | None = None
