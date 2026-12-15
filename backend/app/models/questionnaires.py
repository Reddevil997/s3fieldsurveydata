import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, TimestampMixin


class VersionStatus(enum.StrEnum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"   # visible to assigned surveyors
    RETIRED = "retired"


class Questionnaire(IdMixin, TimestampMixin, Base):
    __tablename__ = "questionnaires"
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(300))
    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    __table_args__ = (Index("ix_questionnaires_project_id", "project_id"),)


class QuestionnaireVersion(IdMixin, TimestampMixin, Base):
    __tablename__ = "questionnaire_versions"
    questionnaire_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("questionnaires.id", ondelete="CASCADE")
    )
    version: Mapped[int]
    definition: Mapped[dict] = mapped_column(JSONB)  # see docs/api/questionnaire-definition.md
    status: Mapped[VersionStatus] = mapped_column(
        Enum(VersionStatus, name="questionnaire_version_status", values_callable=lambda e: [x.value for x in e]),
        default=VersionStatus.DRAFT,
    )
    source: Mapped[str] = mapped_column(String(16), default="manual")  # manual | claude
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    frozen: Mapped[bool] = mapped_column(default=False)  # true once any survey uses it
    __table_args__ = (UniqueConstraint("questionnaire_id", "version", name="uq_qv_version"),)
