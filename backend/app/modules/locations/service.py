"""Work days and location tracking use cases. Each public method is one transaction."""

import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy.orm import Session

from app.core import audit
from app.core.config import Settings
from app.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.models.locations import LocationPoint, WorkDay
from app.modules.identity.domain import Action, Actor
from app.modules.locations import domain
from app.modules.locations.repository import LocationRepository, geo
from app.modules.sync.service import run_idempotent

_POINT_NS = uuid.UUID("5b0b6c55-3f1e-4d55-a1d7-6a0b9c3c2f10")


def derived_client_id(client_id: uuid.UUID, kind: str) -> uuid.UUID:
    """Stable id for a location point created as a side effect of another device item."""
    return uuid.uuid5(_POINT_NS, f"{client_id}:{kind}")


class LocationService:
    def __init__(self, session: Session, settings: Settings):
        self.s = session
        self.cfg = settings
        self.repo = LocationRepository(session)

    # ---- helpers ---------------------------------------------------------
    def work_day_out(self, wd: WorkDay) -> dict:
        loc = self.repo.work_day_location(wd.id)
        return {"id": wd.id, "day": wd.day, "checked_in_at": wd.checked_in_at,
                "check_in_location": {"lat": loc[0], "lng": loc[1]} if loc else None,
                "checked_out_at": wd.checked_out_at, "auto_closed": wd.auto_closed}

    def _require_collect(self, actor: Actor) -> None:
        if not actor.can(Action.COLLECT):
            raise Forbidden("Only surveyors record work days and locations")

    def _check_time(self, at: datetime, field: str) -> None:
        if p := domain.time_problem(at, datetime.now(UTC), field):
            raise ValidationFailed("Invalid time", [{"field": field, "issue": p}])

    def _add_point(self, surveyor_id, client_id, at: datetime, lat, lng, accuracy, source,
                   work_day_id, mocked=False) -> None:
        self.s.add(LocationPoint(
            client_id=client_id, surveyor_id=surveyor_id, work_day_id=work_day_id, recorded_at=at,
            received_at=datetime.now(UTC), point=geo(lat, lng), accuracy_m=accuracy, source=source,
            mocked=mocked))

    def _close_stale_days(self, surveyor_id: uuid.UUID, before: date) -> None:
        for wd in self.repo.open_work_days(surveyor_id, lock=True):
            if wd.day < before:
                self._auto_close(wd)

    def _auto_close(self, wd: WorkDay) -> None:
        wd.checked_out_at = domain.auto_checkout_time(wd.day, wd.checked_in_at, self.cfg.timezone,
                                                      self.cfg.auto_checkout_hour_local)
        wd.auto_closed = True
        audit.record(self.s, None, "workday.auto_close", "work_day", wd.id,
                     surveyor_id=wd.surveyor_id)

    # ---- work days -------------------------------------------------------
    def check_in(self, actor: Actor, client_id: uuid.UUID, at: datetime, location: dict
                 ) -> tuple[dict, bool]:
        def load(server_id: str) -> dict:
            return self.work_day_out(self.s.get(WorkDay, uuid.UUID(server_id)))

        def process():
            self._require_collect(actor)
            self._check_time(at, "at")
            day = domain.local_day(at, self.cfg.timezone)
            self._close_stale_days(actor.user_id, day)
            wd = self.repo.work_day_for(actor.user_id, day, lock=True)
            if wd is None:
                wd = WorkDay(client_id=client_id, surveyor_id=actor.user_id, day=day, checked_in_at=at,
                             check_in_location=geo(location["lat"], location["lng"]))
                self.repo.add(wd)
                audit.record(self.s, actor, "workday.check_in", "work_day", wd.id)
            elif wd.checked_out_at is not None:
                # Checking in again on the same day re-opens it (e.g. accidental check-out).
                wd.checked_out_at = None
                wd.check_out_location = None
                wd.auto_closed = False
                audit.record(self.s, actor, "workday.reopen", "work_day", wd.id)
            self._add_point(actor.user_id, derived_client_id(client_id, "check_in"), at,
                            location["lat"], location["lng"], location.get("accuracy_m"),
                            "check_in", wd.id)
            self.s.flush()
            return self.work_day_out(wd), wd.id

        return run_idempotent(self.s, actor, client_id, "check_in", load, process)

    def check_out(self, actor: Actor, client_id: uuid.UUID, at: datetime, location: dict | None
                  ) -> tuple[dict, bool]:
        def load(server_id: str) -> dict:
            return self.work_day_out(self.s.get(WorkDay, uuid.UUID(server_id)))

        def process():
            self._require_collect(actor)
            self._check_time(at, "at")
            wd = self.repo.latest_open_work_day(actor.user_id)
            if wd is None:
                raise Conflict("No open work day to check out of")
            if at < wd.checked_in_at:
                raise ValidationFailed("Check-out before check-in",
                                       [{"field": "at", "issue": "is before the check-in time"}])
            wd.checked_out_at = at
            if location:
                wd.check_out_location = geo(location["lat"], location["lng"])
                self._add_point(actor.user_id, derived_client_id(client_id, "check_out"), at,
                                location["lat"], location["lng"], location.get("accuracy_m"),
                                "check_out", wd.id)
            audit.record(self.s, actor, "workday.check_out", "work_day", wd.id)
            self.s.flush()
            return self.work_day_out(wd), wd.id

        return run_idempotent(self.s, actor, client_id, "check_out", load, process)

    def current(self, actor: Actor) -> dict:
        today = domain.local_day(datetime.now(UTC), self.cfg.timezone)
        wd = self.repo.work_day_for(actor.user_id, today)
        if wd is None or wd.checked_out_at is not None:
            raise NotFound("No open work day today")
        return self.work_day_out(wd)

    def auto_checkout(self, now: datetime | None = None) -> int:
        """Close every open work day whose local cut-off hour has passed. Returns how many."""
        now = now or datetime.now(UTC)
        closed = 0
        for wd in self.repo.open_work_days(lock=True):
            if domain.auto_checkout_due(wd.day, now, self.cfg.timezone,
                                        self.cfg.auto_checkout_hour_local):
                self._auto_close(wd)
                closed += 1
        self.s.commit()
        return closed

    # ---- points ----------------------------------------------------------
    def record_batch(self, actor: Actor, points: list[dict]) -> dict:
        self._require_collect(actor)
        if len(points) > domain.MAX_BATCH_POINTS:
            raise ValidationFailed("Too many points",
                                   [{"field": "points", "issue": f"at most {domain.MAX_BATCH_POINTS}"}])
        now = datetime.now(UTC)
        ids = [p["client_id"] for p in points]
        existing = self.repo.existing_point_ids(ids)
        accepted, duplicates, rejected, seen = [], [], [], set()
        day_cache: dict[date, uuid.UUID | None] = {}
        for p in points:
            cid = p["client_id"]
            if cid in existing or cid in seen:
                duplicates.append(cid)
                continue
            problem = domain.point_problem(p["lat"], p["lng"], p.get("accuracy_m"), p["recorded_at"],
                                           p.get("source", "periodic"), now)
            if problem:
                rejected.append({"client_id": cid, "error": problem})
                continue
            day = domain.local_day(p["recorded_at"], self.cfg.timezone)
            if day not in day_cache:
                wd = self.repo.work_day_for(actor.user_id, day)
                day_cache[day] = wd.id if wd else None
            self._add_point(actor.user_id, cid, p["recorded_at"], p["lat"], p["lng"],
                            p.get("accuracy_m"), p.get("source", "periodic"), day_cache[day],
                            p.get("mocked", False))
            seen.add(cid)
            accepted.append(cid)
        self.s.commit()
        return {"accepted": accepted, "duplicates": duplicates, "rejected": rejected}

    # ---- views -----------------------------------------------------------
    def _require_view_all(self, actor: Actor) -> None:
        if not actor.can(Action.VIEW_ALL_LOCATIONS):
            raise Forbidden("Not allowed to view surveyor locations")

    def live(self, actor: Actor) -> list[dict]:
        self._require_view_all(actor)
        now = datetime.now(UTC)
        today = domain.local_day(now, self.cfg.timezone)
        checked_in = self.repo.checked_in_surveyor_ids(today)
        out = []
        for sid, name, lat, lng, recorded_at, acc, received_at in self.repo.latest_points(
                now - timedelta(hours=24)):
            out.append({
                "surveyor": {"id": sid, "full_name": name}, "lat": lat, "lng": lng,
                "recorded_at": recorded_at, "accuracy_m": acc,
                "online": domain.is_online(received_at, now, self.cfg.live_position_refresh_seconds),
                "checked_in": sid in checked_in,
            })
        return out

    def _resolve_surveyor(self, actor: Actor, surveyor_id: uuid.UUID | None) -> uuid.UUID:
        if surveyor_id is None or surveyor_id == actor.user_id:
            if actor.is_admin and surveyor_id is None:
                raise ValidationFailed("surveyor_id is required",
                                       [{"field": "surveyor_id", "issue": "required"}])
            return actor.user_id
        self._require_view_all(actor)
        if self.repo.user(surveyor_id) is None:
            raise NotFound("Surveyor not found")
        return surveyor_id

    def history(self, actor: Actor, surveyor_id: uuid.UUID | None, day: date) -> dict:
        sid = self._resolve_surveyor(actor, surveyor_id)
        start, end = domain.day_bounds(day, self.cfg.timezone)
        points = [{"lat": lat, "lng": lng, "recorded_at": at, "source": src}
                  for _, lat, lng, at, src, _m in self.repo.trail([sid], start, end)]
        surveys = [{"id": i, "lat": lat, "lng": lng, "submitted_at": at, "project_id": pid}
                   for i, _, lat, lng, at, pid, _f in self.repo.survey_pins([sid], None, start, end)]
        wd = self.repo.work_day_for(sid, day)
        return {"points": points, "surveys": surveys,
                "work_day": self.work_day_out(wd) if wd else None}

    def coverage(self, actor: Actor, project_id: uuid.UUID | None, surveyor_id: uuid.UUID | None,
                 date_from: date | None, date_to: date | None) -> dict:
        if actor.can(Action.VIEW_ALL_LOCATIONS):
            surveyors = [surveyor_id] if surveyor_id else None
        elif surveyor_id in (None, actor.user_id):
            surveyors = [actor.user_id]
        else:
            raise Forbidden("Not allowed to view surveyor locations")
        if project_id and surveyors is None:
            surveyors = self.repo.project_surveyor_ids(project_id)
        today = domain.local_day(datetime.now(UTC), self.cfg.timezone)
        try:
            d0, d1 = domain.coverage_range(date_from, date_to, today)
        except ValueError as exc:
            raise ValidationFailed("Invalid date range", [{"field": "from", "issue": str(exc)}]) from exc
        start, _ = domain.day_bounds(d0, self.cfg.timezone)
        _, end = domain.day_bounds(d1, self.cfg.timezone)

        features: list[dict] = []
        trails: dict[tuple[uuid.UUID, date], list] = {}
        for sid, lat, lng, at, _src, _m in self.repo.trail(surveyors, start, end):
            trails.setdefault((sid, domain.local_day(at, self.cfg.timezone)), []).append((lng, lat))
        pins = self.repo.survey_pins(surveyors, project_id, start, end)
        names = self.repo.full_names({k[0] for k in trails} | {p[1] for p in pins})
        for (sid, day), coords in trails.items():
            geometry = ({"type": "LineString", "coordinates": [list(c) for c in coords]}
                        if len(coords) > 1 else {"type": "Point", "coordinates": list(coords[0])})
            features.append({"type": "Feature", "geometry": geometry, "properties": {
                "kind": "trail", "surveyor_id": str(sid), "surveyor_name": names.get(sid),
                "day": day.isoformat(), "points": len(coords)}})
        for sv_id, sid, lat, lng, at, pid, flags in pins:
            features.append({"type": "Feature",
                             "geometry": {"type": "Point", "coordinates": [lng, lat]},
                             "properties": {"kind": "survey", "survey_id": str(sv_id),
                                            "surveyor_id": str(sid), "surveyor_name": names.get(sid),
                                            "project_id": str(pid), "submitted_at": at.isoformat(),
                                            "flags": flags or []}})
        return {"type": "FeatureCollection", "features": features}
