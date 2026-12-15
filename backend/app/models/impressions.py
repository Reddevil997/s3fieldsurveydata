import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, TimestampMixin


class Impression(IdMixin, TimestampMixin, Base):
    __tablename__ = "impressions"
    survey_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("surveys.id", ondelete="CASCADE"))
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    scope: Mapped[str] = mapped_column(String(8))  # survey | project
    summary: Mapped[str] = mapped_column(Text)
    structured: Mapped[dict] = mapped_column(JSONB, default=dict)  # interest, needs, objections...
    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    via: Mapped[str] = mapped_column(String(8), default="mcp")
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint(
            "(scope = 'survey' AND survey_id IS NOT NULL) OR (scope = 'project')", name="scope"
        ),
        Index("ix_impressions_project_id", "project_id", "created_at"),
    )
