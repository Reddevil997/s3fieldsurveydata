import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field


class SurveyLocationIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    accuracy_m: float | None = Field(default=None, ge=0)
    mocked: bool = False


class RespondentIn(BaseModel):
    profile: dict[str, Any] = Field(default_factory=dict)


class SubmitSurveyRequest(BaseModel):
    client_id: uuid.UUID
    project_id: uuid.UUID
    questionnaire_version_id: uuid.UUID
    respondent: RespondentIn = Field(default_factory=RespondentIn)
    answers: dict[str, Any]
    started_at: datetime
    submitted_at: datetime
    language: str = Field(min_length=2, max_length=5)
    location: SurveyLocationIn | None = None


class SubmitSurveyResponse(BaseModel):
    id: uuid.UUID
    client_id: uuid.UUID
    respondent_code: str
    flags: list[str]
    submitted_at: datetime


class PersonRef(BaseModel):
    id: uuid.UUID
    full_name: str


class LocationOut(BaseModel):
    lat: float
    lng: float
    accuracy_m: float | None = None


class SurveySummary(BaseModel):
    id: uuid.UUID
    client_id: uuid.UUID
    project_id: uuid.UUID
    surveyor: PersonRef
    respondent_code: str
    submitted_at: datetime
    language: str
    location: LocationOut | None
    flags: list[str]


class TranscriptOut(BaseModel):
    status: str
    language: str | None
    segments: list
    text: str


class RecordingOut(BaseModel):
    id: uuid.UUID
    file_id: uuid.UUID
    duration_seconds: float | None
    transcript: TranscriptOut | None


class SurveyDetail(SurveySummary):
    answers: dict[str, Any]
    questionnaire_version_id: uuid.UUID
    respondent_profile: dict[str, Any]
    started_at: datetime
    insights_count: int
    recordings: list[RecordingOut]


class ProjectCount(BaseModel):
    project_id: uuid.UUID
    name: str
    status: str
    target_count: int
    surveys_total: int
    surveys_today: int


class DashboardOut(BaseModel):
    surveys_today: int
    surveys_total: int
    active_projects: int
    checked_in_now: int
    unsynced_rejections: int
    flagged_today: int
    by_project: list[ProjectCount]


class SurveyFilters(BaseModel):
    project_id: uuid.UUID | None = None
    surveyor_id: uuid.UUID | None = None
    date_from: date | None = None
    date_to: date | None = None
