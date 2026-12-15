import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class AddRecordingRequest(BaseModel):
    client_id: uuid.UUID
    file_id: uuid.UUID
    duration_seconds: float | None = None
    started_at: datetime | None = None


class Segment(BaseModel):
    speaker: str | int | None = None
    start: float | None = None
    end: float | None = None
    text: str


class TranscriptSource(BaseModel):
    type: Literal["recording", "voice_note"]
    id: uuid.UUID
    survey_id: uuid.UUID | None


class TranscriptOut(BaseModel):
    id: uuid.UUID
    status: Literal["pending", "done", "failed", "disabled"]
    provider: str
    language: str | None
    segments: list[Segment]
    text: str
    error: str | None
    source: TranscriptSource | None = None
    updated_at: datetime


class RecordingOut(BaseModel):
    id: uuid.UUID
    client_id: uuid.UUID
    survey_id: uuid.UUID
    file_id: uuid.UUID
    duration_seconds: float | None
    started_at: datetime | None
    created_at: datetime
    transcript: TranscriptOut | None = Field(default=None)
