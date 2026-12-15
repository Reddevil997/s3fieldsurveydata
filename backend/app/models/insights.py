import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, TimestampMixin, utcnow


class InsightEntry(IdMixin, TimestampMixin, Base):
    __tablename__ = "insight_entries"
    client_id: Mapped[uuid.UUID] = mapped_column(unique=True)
    survey_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("surveys.id", ondelete="CASCADE"))
    author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("insight_entries.id"))
    kind: Mapped[str] = mapped_column(String(8))  # note | voice | chat
    text: Mapped[str] = mapped_column(Text, default="")
    audio_file_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("stored_files.id"))
    transcript_status: Mapped[str] = mapped_column(String(16), default="none")
    deleted: Mapped[bool] = mapped_column(default=False)
    revision: Mapped[int] = mapped_column(default=1)
    __table_args__ = (Index("ix_insight_entries_survey_id", "survey_id", "created_at"),)


class InsightRevision(IdMixin, Base):
    __tablename__ = "insight_revisions"
    entry_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("insight_entries.id", ondelete="CASCADE"))
    revision: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    edited_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    edited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (Index("ix_insight_revisions_entry_id", "entry_id"),)


class Attachment(IdMixin, TimestampMixin, Base):
    __tablename__ = "attachments"
    client_id: Mapped[uuid.UUID] = mapped_column(unique=True)
    entry_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("insight_entries.id", ondelete="CASCADE"))
    file_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stored_files.id"))
    caption: Mapped[str] = mapped_column(String(500), default="")
    __table_args__ = (Index("ix_attachments_entry_id", "entry_id"),)
