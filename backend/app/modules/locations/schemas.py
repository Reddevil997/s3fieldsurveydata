import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class PointIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    accuracy_m: float | None = Field(default=None, ge=0)


class PointOut(BaseModel):
    lat: float
    lng: float


class CheckInRequest(BaseModel):
    client_id: uuid.UUID
    at: datetime
    location: PointIn


class CheckOutRequest(BaseModel):
    client_id: uuid.UUID
    at: datetime
    location: PointIn | None = None


class WorkDayOut(BaseModel):
    id: uuid.UUID
    day: date
    checked_in_at: datetime
    check_in_location: PointOut | None
    checked_out_at: datetime | None
    auto_closed: bool


class LocationPointIn(BaseModel):
    client_id: uuid.UUID
    recorded_at: datetime
    lat: float
    lng: float
    accuracy_m: float | None = None
    source: Literal["periodic", "survey", "check_in", "check_out"] = "periodic"
    mocked: bool = False


class LocationBatchRequest(BaseModel):
    points: list[LocationPointIn] = Field(max_length=500)


class RejectedPoint(BaseModel):
    client_id: uuid.UUID
    error: str


class LocationBatchResponse(BaseModel):
    accepted: list[uuid.UUID]
    duplicates: list[uuid.UUID]
    rejected: list[RejectedPoint]


class PersonRef(BaseModel):
    id: uuid.UUID
    full_name: str


class LivePosition(BaseModel):
    surveyor: PersonRef
    lat: float
    lng: float
    recorded_at: datetime
    accuracy_m: float | None
    online: bool
    checked_in: bool


class TrailPoint(BaseModel):
    lat: float
    lng: float
    recorded_at: datetime
    source: str


class SurveyPin(BaseModel):
    id: uuid.UUID
    lat: float
    lng: float
    submitted_at: datetime
    project_id: uuid.UUID


class HistoryResponse(BaseModel):
    points: list[TrailPoint]
    surveys: list[SurveyPin]
    work_day: WorkDayOut | None


class Feature(BaseModel):
    type: Literal["Feature"] = "Feature"
    geometry: dict
    properties: dict


class FeatureCollection(BaseModel):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: list[Feature]
