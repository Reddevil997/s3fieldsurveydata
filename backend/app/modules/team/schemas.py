import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class SurveyorRef(BaseModel):
    id: uuid.UUID
    full_name: str
    username: str
    status: str | None = None


class PerformanceRow(BaseModel):
    rank: int
    surveyor: SurveyorRef
    surveys_today: int
    surveys_week: int
    surveys_total: int
    valid_total: int
    flagged: int
    rejected: int
    today_target_pct: float | None
    week_target_pct: float | None
    total_target: int | None
    total_target_pct: float | None
    days_worked: int
    hours_in_field: float
    avg_surveys_per_day: float | None
    first_check_in_at: datetime | None
    last_check_in_at: datetime | None
    checked_in_today_at: datetime | None


class Targets(BaseModel):
    daily: int | None
    weekly: int | None


class PerformanceOut(BaseModel):
    today: date
    week_start: date
    from_: date | None = Field(alias="from")
    to: date | None
    project_id: uuid.UUID | None
    targets: Targets
    ranking_rule: str
    items: list[PerformanceRow]


class Point(BaseModel):
    lat: float
    lng: float


class AttendanceRow(BaseModel):
    id: uuid.UUID
    day: date
    surveyor: SurveyorRef
    checked_in_at: datetime
    check_in_location: Point | None
    checked_out_at: datetime | None
    check_out_location: Point | None
    auto_closed: bool
    status: Literal["in_field", "checked_out", "auto_closed"]
    hours: float
    surveys: int


class AttendanceSummary(BaseModel):
    surveyor: SurveyorRef
    days_present: int
    total_hours: float
    average_hours_per_day: float
    days_not_checked_out: int
    surveys: int


class AttendanceOut(BaseModel):
    from_: date = Field(alias="from")
    to: date
    items: list[AttendanceRow]
    summary: list[AttendanceSummary]


class AttendanceExportRequest(BaseModel):
    date_from: date = Field(alias="from")
    date_to: date = Field(alias="to")
    surveyor_id: uuid.UUID | None = None
    format: Literal["xlsx", "csv"] = "xlsx"

    model_config = {"populate_by_name": True}


class ExportOut(BaseModel):
    file_id: uuid.UUID
    filename: str
    rows: int
