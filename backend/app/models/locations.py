import uuid
from datetime import date, datetime

from geoalchemy2 import Geography
from sqlalchemy import Date, DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, TimestampMixin


class WorkDay(IdMixin, TimestampMixin, Base):
    __tablename__ = "work_days"
    client_id: Mapped[uuid.UUID] = mapped_column(unique=True)
    surveyor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    day: Mapped[date] = mapped_column(Date)  # local date (Asia/Kolkata)
    checked_in_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    check_in_location = mapped_column(Geography("POINT", srid=4326, spatial_index=False), nullable=True)
    checked_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    check_out_location = mapped_column(Geography("POINT", srid=4326, spatial_index=False), nullable=True)
    auto_closed: Mapped[bool] = mapped_column(default=False)
    __table_args__ = (
        UniqueConstraint("surveyor_id", "day", name="uq_work_day_surveyor_day"),
    )


class LocationPoint(IdMixin, Base):
    __tablename__ = "location_points"
    client_id: Mapped[uuid.UUID] = mapped_column(unique=True)
    surveyor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    work_day_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("work_days.id"))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    point = mapped_column(Geography("POINT", srid=4326, spatial_index=False), nullable=False)
    accuracy_m: Mapped[float | None]
    source: Mapped[str] = mapped_column(String(16))  # periodic|survey|check_in|check_out
    mocked: Mapped[bool] = mapped_column(default=False)
    # Queries: trail of a surveyor for a day (ordered by time); latest per surveyor; bbox
    __table_args__ = (
        Index("ix_location_points_surveyor_time", "surveyor_id", "recorded_at"),
        Index("ix_location_points_point", "point", postgresql_using="gist"),
    )
