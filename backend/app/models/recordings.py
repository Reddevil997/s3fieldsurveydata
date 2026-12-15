import uuid
from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, TimestampMixin


class StoredFile(IdMixin, TimestampMixin, Base):
    """Any binary stored in object storage (audio, photos, documents)."""

    __tablename__ = "stored_files"
    storage_key: Mapped[str] = mapped_column(String(500), unique=True)
    filename: Mapped[str] = mapped_column(String(300))
    content_type: Mapped[str] = mapped_column(String(120))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str | None] = mapped_column(String(64))
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    __table_args__ = (CheckConstraint("size_bytes >= 0", name="size_nonneg"),)


class UploadSession(IdMixin, TimestampMixin, Base):
    """Resumable chunked upload. client_id makes start idempotent."""

    __tablename__ = "upload_sessions"
    client_id: Mapped[uuid.UUID] = mapped_column(unique=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    filename: Mapped[str] = mapped_column(String(300))
    content_type: Mapped[str] = mapped_column(String(120))
    total_bytes: Mapped[int] = mapped_column(BigInteger)
    received_bytes: Mapped[int] = mapped_column(BigInteger, default=0)
    purpose: Mapped[str] = mapped_column(String(16))  # recording|attachment|voice_note|document
    completed_file_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("stored_files.id"))
    __table_args__ = (CheckConstraint("received_bytes <= total_bytes", name="received_le_total"),)


class Recording(IdMixin, TimestampMixin, Base):
    __tablename__ = "recordings"
    client_id: Mapped[uuid.UUID] = mapped_column(unique=True)
    survey_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("surveys.id", ondelete="CASCADE"))
    file_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stored_files.id"))
    duration_seconds: Mapped[float | None]
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (Index("ix_recordings_survey_id", "survey_id"),)


class Transcript(IdMixin, TimestampMixin, Base):
    __tablename__ = "transcripts"
    recording_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("recordings.id", ondelete="CASCADE"), unique=True)
    voice_entry_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("insight_entries.id", ondelete="CASCADE"), unique=True)
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending|done|failed|disabled
    provider: Mapped[str] = mapped_column(String(32), default="none")
    language: Mapped[str | None] = mapped_column(String(8))
    segments: Mapped[list] = mapped_column(JSONB, default=list)  # [{speaker,start,end,text}]
    text: Mapped[str] = mapped_column(default="")
    error: Mapped[str | None] = mapped_column(String(1000))
    __table_args__ = (
        CheckConstraint("(recording_id IS NULL) <> (voice_entry_id IS NULL)", name="one_source"),
    )
