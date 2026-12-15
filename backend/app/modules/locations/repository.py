"""Persistence for work days and location points (PostGIS geography columns)."""

import uuid
from datetime import date, datetime

from geoalchemy2 import Geometry
from geoalchemy2.elements import WKTElement
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.models.identity import User, UserStatus
from app.models.locations import LocationPoint, WorkDay
from app.models.projects import ProjectAssignment
from app.models.surveys import Survey


def geo(lat: float, lng: float) -> WKTElement:
    return WKTElement(f"POINT({lng!r} {lat!r})", srid=4326)


def lat_of(col):
    return func.ST_Y(col.cast(Geometry))


def lng_of(col):
    return func.ST_X(col.cast(Geometry))


class LocationRepository:
    def __init__(self, session: Session):
        self.s = session

    # ---- work days -------------------------------------------------------
    def work_day_by_client_id(self, client_id: uuid.UUID) -> WorkDay | None:
        return self.s.scalar(select(WorkDay).where(WorkDay.client_id == client_id))

    def work_day_for(self, surveyor_id: uuid.UUID, day: date, lock: bool = False) -> WorkDay | None:
        stmt = select(WorkDay).where(WorkDay.surveyor_id == surveyor_id, WorkDay.day == day)
        if lock:
            stmt = stmt.with_for_update()
        return self.s.scalar(stmt)

    def open_work_days(self, surveyor_id: uuid.UUID | None = None, lock: bool = False) -> list[WorkDay]:
        stmt = select(WorkDay).where(WorkDay.checked_out_at.is_(None))
        if surveyor_id:
            stmt = stmt.where(WorkDay.surveyor_id == surveyor_id)
        stmt = stmt.order_by(WorkDay.day)
        if lock:
            stmt = stmt.with_for_update(skip_locked=True)
        return list(self.s.scalars(stmt))

    def latest_open_work_day(self, surveyor_id: uuid.UUID) -> WorkDay | None:
        return self.s.scalar(
            select(WorkDay).where(WorkDay.surveyor_id == surveyor_id, WorkDay.checked_out_at.is_(None))
            .order_by(WorkDay.day.desc()).limit(1)
        )

    def add(self, obj) -> None:
        self.s.add(obj)
        self.s.flush()

    def work_day_location(self, wd_id: uuid.UUID) -> tuple[float, float] | None:
        row = self.s.execute(
            select(lat_of(WorkDay.check_in_location), lng_of(WorkDay.check_in_location))
            .where(WorkDay.id == wd_id, WorkDay.check_in_location.is_not(None))
        ).first()
        return (row[0], row[1]) if row else None

    def checked_in_surveyor_ids(self, day: date) -> set[uuid.UUID]:
        return set(self.s.scalars(
            select(WorkDay.surveyor_id).where(WorkDay.day == day, WorkDay.checked_out_at.is_(None))
        ))

    # ---- points ----------------------------------------------------------
    def existing_point_ids(self, client_ids: list[uuid.UUID]) -> set[uuid.UUID]:
        if not client_ids:
            return set()
        return set(self.s.scalars(
            select(LocationPoint.client_id).where(LocationPoint.client_id.in_(client_ids))
        ))

    def latest_points(self, since: datetime):
        """Latest point per active surveyor recorded since `since` (DISTINCT ON uses
        ix_location_points_surveyor_time)."""
        lp = LocationPoint
        stmt = (
            select(lp.surveyor_id, User.full_name, lat_of(lp.point), lng_of(lp.point),
                   lp.recorded_at, lp.accuracy_m, lp.received_at)
            .join(User, User.id == lp.surveyor_id)
            .where(lp.recorded_at >= since, User.status == UserStatus.ACTIVE)
            .order_by(lp.surveyor_id, lp.recorded_at.desc())
            .ext(distinct_on(lp.surveyor_id))
        )
        return self.s.execute(stmt).all()

    def trail(self, surveyor_ids: list[uuid.UUID] | None, start: datetime, end: datetime):
        lp = LocationPoint
        stmt = (
            select(lp.surveyor_id, lat_of(lp.point), lng_of(lp.point), lp.recorded_at, lp.source,
                   lp.mocked)
            .where(lp.recorded_at >= start, lp.recorded_at < end)
            .order_by(lp.surveyor_id, lp.recorded_at)
        )
        if surveyor_ids is not None:
            stmt = stmt.where(lp.surveyor_id.in_(surveyor_ids))
        return self.s.execute(stmt).all()

    def survey_pins(self, surveyor_ids: list[uuid.UUID] | None, project_id: uuid.UUID | None,
                    start: datetime, end: datetime):
        stmt = (
            select(Survey.id, Survey.surveyor_id, lat_of(Survey.location), lng_of(Survey.location),
                   Survey.submitted_at, Survey.project_id, Survey.flags)
            .where(Survey.deleted.is_(False), Survey.location.is_not(None),
                   Survey.submitted_at >= start, Survey.submitted_at < end)
            .order_by(Survey.submitted_at)
        )
        if surveyor_ids is not None:
            stmt = stmt.where(Survey.surveyor_id.in_(surveyor_ids))
        if project_id:
            stmt = stmt.where(Survey.project_id == project_id)
        return self.s.execute(stmt).all()

    def project_surveyor_ids(self, project_id: uuid.UUID) -> list[uuid.UUID]:
        return list(self.s.scalars(
            select(ProjectAssignment.surveyor_id).where(ProjectAssignment.project_id == project_id)
        ))

    def user(self, user_id: uuid.UUID) -> User | None:
        return self.s.get(User, user_id)

    def full_names(self, ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
        if not ids:
            return {}
        return dict(self.s.execute(select(User.id, User.full_name).where(User.id.in_(ids))).all())

    def count_points(self) -> int:
        return self.s.scalar(select(func.count()).select_from(LocationPoint)) or 0
