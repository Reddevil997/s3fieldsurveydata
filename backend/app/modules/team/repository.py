"""Read-only queries for team performance and attendance.

Query patterns use existing indexes: surveys by (surveyor_id, submitted_at), work days by the unique
(surveyor_id, day), sync receipts by (user_id, status, created_at).
"""

import uuid
from datetime import date, datetime

from sqlalchemy import and_, func, select, true
from sqlalchemy.orm import Session

from app.models.identity import User, UserStatus
from app.models.locations import WorkDay
from app.models.surveys import Survey
from app.models.sync import SyncReceipt
from app.modules.identity.domain import Role
from app.modules.locations.repository import lat_of, lng_of


class TeamRepository:
    def __init__(self, session: Session):
        self.s = session

    def surveyors(self, surveyor_id: uuid.UUID | None = None) -> list[User]:
        q = select(User).where(User.role == Role.SURVEYOR, User.status != UserStatus.DELETED)
        if surveyor_id:
            q = q.where(User.id == surveyor_id)
        return list(self.s.scalars(q.order_by(User.full_name)))

    def survey_counts(self, today_start: datetime, week_start: datetime, start: datetime | None,
                      end: datetime | None, project_id: uuid.UUID | None) -> dict[uuid.UUID, dict]:
        conds = []
        if start:
            conds.append(Survey.submitted_at >= start)
        if end:
            conds.append(Survey.submitted_at < end)
        in_period = and_(*conds) if conds else true()
        flagged = func.jsonb_array_length(Survey.flags) > 0
        q = (select(Survey.surveyor_id,
                    func.count().filter(Survey.submitted_at >= today_start).label("today"),
                    func.count().filter(Survey.submitted_at >= week_start).label("week"),
                    func.count().filter(in_period).label("total"),
                    func.count().filter(and_(in_period, flagged)).label("flagged"))
             .where(Survey.deleted.is_(False))
             .group_by(Survey.surveyor_id))
        if project_id:
            q = q.where(Survey.project_id == project_id)
        return {r.surveyor_id: r._asdict() for r in self.s.execute(q)}

    def rejected_counts(self, start: datetime | None, end: datetime | None) -> dict[uuid.UUID, int]:
        """Survey submissions the server rejected and the surveyor has not yet fixed and resent."""
        q = (select(SyncReceipt.user_id, func.count())
             .where(SyncReceipt.item_type == "survey", SyncReceipt.status == "rejected")
             .group_by(SyncReceipt.user_id))
        if start:
            q = q.where(SyncReceipt.created_at >= start)
        if end:
            q = q.where(SyncReceipt.created_at < end)
        return dict(self.s.execute(q).all())

    def work_days(self, date_from: date | None, date_to: date | None,
                  surveyor_id: uuid.UUID | None = None) -> list[dict]:
        q = select(WorkDay.id, WorkDay.surveyor_id, WorkDay.day, WorkDay.checked_in_at,
                   WorkDay.checked_out_at, WorkDay.auto_closed,
                   lat_of(WorkDay.check_in_location).label("in_lat"),
                   lng_of(WorkDay.check_in_location).label("in_lng"),
                   lat_of(WorkDay.check_out_location).label("out_lat"),
                   lng_of(WorkDay.check_out_location).label("out_lng"))
        if date_from:
            q = q.where(WorkDay.day >= date_from)
        if date_to:
            q = q.where(WorkDay.day <= date_to)
        if surveyor_id:
            q = q.where(WorkDay.surveyor_id == surveyor_id)
        return [r._asdict() for r in self.s.execute(q.order_by(WorkDay.day.desc(), WorkDay.checked_in_at))]

    def surveys_per_work_day(self, work_day_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
        if not work_day_ids:
            return {}
        q = (select(Survey.work_day_id, func.count())
             .where(Survey.work_day_id.in_(work_day_ids), Survey.deleted.is_(False))
             .group_by(Survey.work_day_id))
        return dict(self.s.execute(q).all())
