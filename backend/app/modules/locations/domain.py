"""Location and work-day rules.

Pure Python. No FastAPI or SQLAlchemy imports (enforced by tests/unit/test_layering.py).
"""

import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

POINT_SOURCES = frozenset({"periodic", "survey", "check_in", "check_out"})
MAX_BATCH_POINTS = 500
MAX_CLOCK_SKEW = timedelta(minutes=10)      # device clock ahead of server
MAX_POINT_AGE = timedelta(days=30)          # older points are rejected (retention is shorter)
MAX_ACCURACY_M = 100_000.0
MAX_COVERAGE_DAYS = 31
DEFAULT_COVERAGE_DAYS = 7
EARTH_RADIUS_M = 6_371_008.8


@dataclass(frozen=True)
class LatLng:
    lat: float
    lng: float


def local_day(at: datetime, tz: str) -> date:
    """The work day (local calendar date in the configured time zone) an instant belongs to."""
    return at.astimezone(ZoneInfo(tz)).date()


def day_bounds(day: date, tz: str) -> tuple[datetime, datetime]:
    """[start, end) instants of a local calendar day."""
    zone = ZoneInfo(tz)
    start = datetime.combine(day, time.min, tzinfo=zone)
    return start, start + timedelta(days=1)


def coordinate_problem(lat: float, lng: float) -> str | None:
    if not (math.isfinite(lat) and math.isfinite(lng)):
        return "coordinates must be finite numbers"
    if not -90 <= lat <= 90:
        return "lat must be between -90 and 90"
    if not -180 <= lng <= 180:
        return "lng must be between -180 and 180"
    return None


def point_problem(lat: float, lng: float, accuracy_m: float | None, recorded_at: datetime,
                  source: str, now: datetime) -> str | None:
    """Why a device location point is rejected, or None when it is acceptable."""
    if p := coordinate_problem(lat, lng):
        return p
    if accuracy_m is not None and not (0 <= accuracy_m <= MAX_ACCURACY_M):
        return f"accuracy_m must be between 0 and {int(MAX_ACCURACY_M)}"
    if source not in POINT_SOURCES:
        return f"source must be one of {sorted(POINT_SOURCES)}"
    if recorded_at.tzinfo is None:
        return "recorded_at must include a time zone"
    if recorded_at > now + MAX_CLOCK_SKEW:
        return "recorded_at is in the future"
    if recorded_at < now - MAX_POINT_AGE:
        return "recorded_at is too old"
    return None


def time_problem(at: datetime, now: datetime, field: str) -> str | None:
    if at.tzinfo is None:
        return f"{field} must include a time zone"
    if at > now + MAX_CLOCK_SKEW:
        return f"{field} is in the future"
    return None


def distance_m(a: LatLng, b: LatLng) -> float:
    """Great-circle (haversine) distance in metres."""
    p1, p2 = math.radians(a.lat), math.radians(b.lat)
    dp = p2 - p1
    dl = math.radians(b.lng - a.lng)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(h)))


def is_online(last_point_at: datetime | None, now: datetime, refresh_seconds: int) -> bool:
    """Online = a point was received within two live-refresh intervals."""
    return last_point_at is not None and now - last_point_at <= timedelta(seconds=2 * refresh_seconds)


def auto_checkout_due(day: date, now: datetime, tz: str, hour_local: int) -> bool:
    """An open work day is auto-closed once the local clock passes hour_local on that day
    (or any later day)."""
    zone = ZoneInfo(tz)
    cutoff = datetime.combine(day, time(hour=hour_local), tzinfo=zone)
    return now >= cutoff


def auto_checkout_time(day: date, checked_in_at: datetime, tz: str, hour_local: int) -> datetime:
    """When an auto-closed day is recorded as ending: the cutoff, never before check-in."""
    cutoff = datetime.combine(day, time(hour=hour_local), tzinfo=ZoneInfo(tz))
    return max(cutoff, checked_in_at)


def coverage_range(date_from: date | None, date_to: date | None, today: date) -> tuple[date, date]:
    """Resolve and bound the coverage date range. Raises ValueError on an invalid range."""
    end = date_to or today
    start = date_from or (end - timedelta(days=DEFAULT_COVERAGE_DAYS - 1))
    if start > end:
        raise ValueError("from must be on or before to")
    if (end - start).days + 1 > MAX_COVERAGE_DAYS:
        raise ValueError(f"range may cover at most {MAX_COVERAGE_DAYS} days")
    return start, end
