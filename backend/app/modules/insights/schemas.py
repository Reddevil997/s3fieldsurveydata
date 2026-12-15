import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class AttachmentIn(BaseModel):
    client_id: uuid.UUID
    file_id: uuid.UUID
    caption: str = Field(default="", max_length=500)


class CreateEntryRequest(BaseModel):
    client_id: uuid.UUID
    kind: Literal["note", "voice", "chat"]
    text: str | None = Field(default=None, max_length=20000)
    audio_file_id: uuid.UUID | None = None
    parent_id: uuid.UUID | None = None
    attachments: list[AttachmentIn] = Field(default_factory=list, max_length=20)


class EditEntryRequest(BaseModel):
    text: str = Field(max_length=20000)


class AuthorOut(BaseModel):
    id: uuid.UUID
    full_name: str
    role: str


class AttachmentOut(BaseModel):
    id: uuid.UUID
    client_id: uuid.UUID
    entry_id: uuid.UUID
    file_id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int
    caption: str
    created_at: datetime


class VoiceTranscriptOut(BaseModel):
    id: uuid.UUID
    status: Literal["pending", "done", "failed", "disabled"]
    language: str | None
    text: str


class EntryOut(BaseModel):
    id: uuid.UUID
    client_id: uuid.UUID
    survey_id: uuid.UUID
    author: AuthorOut
    parent_id: uuid.UUID | None
    kind: Literal["note", "voice", "chat"]
    text: str
    audio_file_id: uuid.UUID | None
    transcript_status: str
    transcript: VoiceTranscriptOut | None
    revision: int
    deleted: bool
    attachments: list[AttachmentOut]
    created_at: datetime
    updated_at: datetime


class RevisionOut(BaseModel):
    revision: int
    text: str
    edited_by: AuthorOut
    edited_at: datetime
