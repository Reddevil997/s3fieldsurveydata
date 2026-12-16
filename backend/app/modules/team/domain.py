"""Team performance and attendance rules: periods, hours in the field, targets, ranking and the
attendance export layout.

Pure Python. No FastAPI or SQLAlchemy imports (enforced by tests/unit/test_layering.py).
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

MAX_ATTENDANCE_DAYS = 93          # on screen (about a quarter)
MAX_ATTENDANCE_EXPORT_DAYS = 366


def week_start(day: date) -> date:
    """Weeks run Monday to Sunday."""
    return day - timedelta(days=day.weekday())


def range_problem(date_from: date | None, date_to: date | None, max_days: int | None) -> str | None:
    if date_from and date_to:
        if date_from > date_to:
            return "from must be on or before to"
        if max_days and (date_to - date_from).days + 1 > max_days:
            return f"range may cover at most {max_days} days"
    elif max_days and not (date_from and date_to):
        return "from and to are both required"
    return None


def hours_between(start: datetime, end: datetime | None, now: datetime) -> float:
    """Hours of one work day. An open day counts until now (it is still in progress)."""
    stop = end or now
    if stop <= start:
        return 0.0
    return round((stop - start).total_seconds() / 3600, 2)


def target_progress(done: int, target: int) -> float | None:
    """Percent of target reached, or None when no target is set."""
    if target <= 0:
        return None
    return round(100 * done / target, 1)


@dataclass
class SurveyorStats:
    surveyor_id: Any
    full_name: str
    username: str
    status: str
    today: int = 0
    week: int = 0
    total: int = 0
    flagged: int = 0
    rejected: int = 0
    days_worked: int = 0
    hours: float = 0.0
    first_check_in_at: datetime | None = None
    last_check_in_at: datetime | None = None
    checked_in_today_at: datetime | None = None

    @property
    def valid(self) -> int:
        return max(self.total - self.flagged, 0)


def rank(stats: list[SurveyorStats]) -> list[tuple[int, SurveyorStats]]:
    """Simple, explainable ranking: most valid surveys (not flagged) first; ties go to fewer
    rejected submissions, then more hours in the field. Equal on all three → same rank."""
    def key(s: SurveyorStats):
        return (-s.valid, s.rejected, -s.hours)

    ordered = sorted(stats, key=lambda s: (key(s), s.full_name.lower()))
    out: list[tuple[int, SurveyorStats]] = []
    prev = None
    position = 0
    for i, s in enumerate(ordered, start=1):
        if key(s) != prev:
            position = i
            prev = key(s)
        out.append((position, s))
    return out


def performance_row(position: int, s: SurveyorStats, daily_target: int, weekly_target: int) -> dict:
    total_target = daily_target * s.days_worked if daily_target > 0 else 0
    return {
        "rank": position,
        "surveyor": {"id": s.surveyor_id, "full_name": s.full_name, "username": s.username,
                     "status": s.status},
        "surveys_today": s.today, "surveys_week": s.week, "surveys_total": s.total,
        "valid_total": s.valid, "flagged": s.flagged, "rejected": s.rejected,
        "today_target_pct": target_progress(s.today, daily_target),
        "week_target_pct": target_progress(s.week, weekly_target),
        "total_target": total_target or None,
        "total_target_pct": target_progress(s.total, total_target),
        "days_worked": s.days_worked, "hours_in_field": round(s.hours, 2),
        "avg_surveys_per_day": round(s.total / s.days_worked, 1) if s.days_worked else None,
        "first_check_in_at": s.first_check_in_at, "last_check_in_at": s.last_check_in_at,
        "checked_in_today_at": s.checked_in_today_at,
    }


# ---- attendance ---------------------------------------------------------------------------------

ATTENDANCE_COLUMNS = ["date", "surveyor_username", "surveyor_name", "check_in", "check_in_lat",
                      "check_in_lng", "check_in_map", "check_out", "check_out_lat", "check_out_lng",
                      "check_out_map", "hours", "status", "surveys"]
SUMMARY_COLUMNS = ["surveyor_username", "surveyor_name", "days_present", "total_hours",
                   "average_hours_per_day", "days_not_checked_out", "surveys"]


def attendance_status(checked_out_at: datetime | None, auto_closed: bool) -> str:
    if checked_out_at is None:
        return "in_field"
    return "auto_closed" if auto_closed else "checked_out"


def map_link(lat: float | None, lng: float | None) -> str:
    return f"https://maps.google.com/?q={lat:.6f},{lng:.6f}" if lat is not None and lng is not None else ""


def local_hm(at: datetime | None, tz: str) -> str:
    return at.astimezone(ZoneInfo(tz)).strftime("%Y-%m-%d %H:%M") if at else ""


def attendance_table(rows: list[dict], tz: str) -> tuple[list[str], list[list[Any]]]:
    """One row per work day. Each input row has the attendance API fields."""
    out = []
    for r in rows:
        ci, co = r.get("check_in_location") or {}, r.get("check_out_location") or {}
        out.append([
            r["day"].isoformat(), r["surveyor"]["username"], r["surveyor"]["full_name"],
            local_hm(r["checked_in_at"], tz), ci.get("lat", ""), ci.get("lng", ""),
            map_link(ci.get("lat"), ci.get("lng")),
            local_hm(r["checked_out_at"], tz), co.get("lat", ""), co.get("lng", ""),
            map_link(co.get("lat"), co.get("lng")),
            r["hours"], r["status"], r["surveys"],
        ])
    return ATTENDANCE_COLUMNS, out


def attendance_summary(rows: list[dict]) -> list[dict]:
    """Per surveyor totals for stipend and attendance records, sorted by name."""
    by: dict[Any, dict] = {}
    for r in rows:
        sv = r["surveyor"]
        agg = by.setdefault(sv["id"], {"surveyor": sv, "days_present": 0, "total_hours": 0.0,
                                       "days_not_checked_out": 0, "surveys": 0})
        agg["days_present"] += 1
        agg["total_hours"] += r["hours"]
        agg["surveys"] += r["surveys"]
        if r["status"] == "auto_closed":
            agg["days_not_checked_out"] += 1
    out = []
    for agg in by.values():
        agg["total_hours"] = round(agg["total_hours"], 2)
        agg["average_hours_per_day"] = round(agg["total_hours"] / agg["days_present"], 2)
        out.append(agg)
    return sorted(out, key=lambda a: a["surveyor"]["full_name"].lower())


def summary_table(summary: list[dict]) -> list[list[Any]]:
    return [[a["surveyor"]["username"], a["surveyor"]["full_name"], a["days_present"],
             a["total_hours"], a["average_hours_per_day"], a["days_not_checked_out"], a["surveys"]]
            for a in summary]


def to_xlsx(sheets: dict[str, tuple[list[str], list[list[Any]]]]) -> bytes:
    import io

    from openpyxl import Workbook

    wb = Workbook(write_only=True)
    for title, (header, rows) in sheets.items():
        ws = wb.create_sheet(title=title[:31])
        ws.append(header)
        for r in rows:
            ws.append(r)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def export_filename(date_from: date, date_to: date, fmt: str) -> str:
    return f"attendance-{date_from.isoformat()}-to-{date_to.isoformat()}.{fmt}"
