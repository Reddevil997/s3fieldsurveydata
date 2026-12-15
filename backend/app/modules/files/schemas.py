import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class StartUploadRequest(BaseModel):
    client_id: uuid.UUID
    filename: str = Field(min_length=1, max_length=300)
    content_type: str = Field(min_length=3, max_length=120)
    total_bytes: int = Field(gt=0)
    purpose: Literal["recording", "attachment", "voice_note", "document"]


class UploadOut(BaseModel):
    upload_id: uuid.UUID
    received_bytes: int
    total_bytes: int
    chunk_bytes: int
    file_id: uuid.UUID | None = None


class ChunkOut(BaseModel):
    received_bytes: int


class CompleteOut(BaseModel):
    file_id: uuid.UUID


class FileUrlOut(BaseModel):
    url: str
    expires_at: datetime


class FileOut(BaseModel):
    id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int
    sha256: str | None
    created_at: datetime
