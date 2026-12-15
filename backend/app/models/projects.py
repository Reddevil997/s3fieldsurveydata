import enum
import uuid
from datetime import date

from sqlalchemy import (
    CheckConstraint,
    Date,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, TimestampMixin


class ProjectStatus(enum.StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    CLOSED = "closed"


class Project(IdMixin, TimestampMixin, Base):
    __tablename__ = "projects"
    name: Mapped[str] = mapped_column(String(200))
    brief: Mapped[str] = mapped_column(Text, default="")
    target_audience: Mapped[str] = mapped_column(Text, default="")
    goals: Mapped[str] = mapped_column(Text, default="")
    target_count: Mapped[int] = mapped_column(default=0)
    status: Mapped[ProjectStatus] = mapped_column(
        Enum(ProjectStatus, name="project_status", values_callable=lambda e: [x.value for x in e]),
        default=ProjectStatus.DRAFT,
    )
    respondent_fields: Mapped[list] = mapped_column(ARRAY(String), default=list)
    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    deleted: Mapped[bool] = mapped_column(default=False)
    __table_args__ = (CheckConstraint("target_count >= 0", name="target_nonneg"),)


class ProjectAssignment(IdMixin, TimestampMixin, Base):
    __tablename__ = "project_assignments"
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    surveyor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    assigned_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    starts_on: Mapped[date | None] = mapped_column(Date)
    ends_on: Mapped[date | None] = mapped_column(Date)
    active: Mapped[bool] = mapped_column(default=True)
    # Query: projects of a surveyor; surveyors of a project
    __table_args__ = (
        UniqueConstraint("project_id", "surveyor_id", name="uq_assignment_project_surveyor"),
        Index("ix_project_assignments_surveyor_id", "surveyor_id"),
    )


class Document(IdMixin, TimestampMixin, Base):
    __tablename__ = "documents"
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    file_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stored_files.id"))
    title: Mapped[str] = mapped_column(String(300))
    tags: Mapped[list] = mapped_column(ARRAY(String), default=list)
    uploaded_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    __table_args__ = (Index("ix_documents_project_id", "project_id"),)
