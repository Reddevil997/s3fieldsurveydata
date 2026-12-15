import uuid
from datetime import datetime

from geoalchemy2 import Geography
from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, TimestampMixin


class Respondent(IdMixin, TimestampMixin, Base):
    __tablename__ = "respondents"
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(String(32))  # pseudonymous, e.g. R-000123
    profile: Mapped[dict] = mapped_column(JSONB, default=dict)
    __table_args__ = (UniqueConstraint("project_id", "code", name="uq_respondent_code"),)


class Survey(IdMixin, TimestampMixin, Base):
    __tablename__ = "surveys"
    client_id: Mapped[uuid.UUID] = mapped_column(unique=True)  # idempotency key from the device
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"))
    questionnaire_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("questionnaire_versions.id")
    )
    surveyor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    respondent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("respondents.id"))
    work_day_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("work_days.id"))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    language: Mapped[str] = mapped_column(String(5), default="en")
    location = mapped_column(Geography("POINT", srid=4326, spatial_index=False), nullable=True)
    location_accuracy_m: Mapped[float | None]
    flags: Mapped[list] = mapped_column(JSONB, default=list)  # e.g. ["far_from_trail"]
    deleted: Mapped[bool] = mapped_column(default=False)
    # Queries: list by project/surveyor newest first; map pins within a bbox
    __table_args__ = (
        Index("ix_surveys_project_submitted", "project_id", "submitted_at"),
        Index("ix_surveys_surveyor_submitted", "surveyor_id", "submitted_at"),
        Index("ix_surveys_location", "location", postgresql_using="gist"),
    )


class Answer(IdMixin, Base):
    __tablename__ = "answers"
    survey_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("surveys.id", ondelete="CASCADE"))
    question_key: Mapped[str] = mapped_column(String(64))
    value: Mapped[dict | list | str | int | float | None] = mapped_column(JSONB)
    __table_args__ = (UniqueConstraint("survey_id", "question_key", name="uq_answer_question"),)
