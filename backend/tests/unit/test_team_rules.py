"""Team performance and attendance rules (app/modules/team/domain.py)."""

from datetime import UTC, date, datetime, timedelta

from app.modules.team import domain as d

T0 = datetime(2026, 12, 16, 3, 30, tzinfo=UTC)  # 09:00 IST


def _s(name, total=0, flagged=0, rejected=0, hours=0.0, **kw):
    return d.SurveyorStats(surveyor_id=name, full_name=name, username=name.lower(), status="active",
                           total=total, flagged=flagged, rejected=rejected, hours=hours, **kw)


def test_week_starts_monday():
    assert d.week_start(date(2026, 12, 16)) == date(2026, 12, 14)  # Wednesday -> Monday
    assert d.week_start(date(2026, 12, 14)) == date(2026, 12, 14)
    assert d.week_start(date(2026, 12, 20)) == date(2026, 12, 14)  # Sunday belongs to that week


def test_hours_closed_open_and_bad_clock():
    assert d.hours_between(T0, T0 + timedelta(hours=7, minutes=30), T0) == 7.5
    assert d.hours_between(T0, None, T0 + timedelta(hours=2)) == 2.0      # still in the field
    assert d.hours_between(T0, T0 - timedelta(minutes=5), T0) == 0.0      # never negative


def test_target_progress():
    assert d.target_progress(5, 0) is None
    assert d.target_progress(5, 10) == 50.0
    assert d.target_progress(12, 10) == 120.0


def test_ranking_valid_surveys_then_rejected_then_hours():
    a = _s("Asha", total=10, flagged=4)                 # 6 valid
    b = _s("Bala", total=7, flagged=0, rejected=2)      # 7 valid
    c = _s("Chitra", total=7, flagged=0, rejected=0)    # 7 valid, fewer rejected than Bala
    e = _s("Esha", total=6, hours=9)                    # 6 valid, more hours than Asha
    ranked = [(pos, s.full_name) for pos, s in d.rank([a, b, c, e])]
    assert ranked == [(1, "Chitra"), (2, "Bala"), (3, "Esha"), (4, "Asha")]


def test_equal_records_share_a_rank():
    ranked = d.rank([_s("Zed", total=3), _s("Amy", total=3), _s("Max", total=1)])
    assert [(p, s.full_name) for p, s in ranked] == [(1, "Amy"), (1, "Zed"), (3, "Max")]


def test_performance_row_total_target_uses_days_worked():
    row = d.performance_row(1, _s("Asha", total=18, days_worked=2, today=4, week=18), 10, 50)
    assert row["total_target"] == 20 and row["total_target_pct"] == 90.0
    assert row["today_target_pct"] == 40.0 and row["week_target_pct"] == 36.0
    assert row["avg_surveys_per_day"] == 9.0
    none = d.performance_row(1, _s("Bala"), 0, 0)
    assert none["total_target"] is None and none["today_target_pct"] is None


def test_range_rules():
    assert d.range_problem(date(2026, 12, 2), date(2026, 12, 1), None) == "from must be on or before to"
    assert d.range_problem(None, None, None) is None
    assert d.range_problem(None, date(2026, 12, 1), 31) == "from and to are both required"
    assert "at most 31" in d.range_problem(date(2026, 1, 1), date(2026, 3, 1), 31)


def _row(name, day, hours, status="checked_out", surveys=1, lat=17.4):
    return {"day": day, "surveyor": {"id": name, "full_name": name, "username": name.lower()},
            "checked_in_at": T0, "checked_out_at": T0 + timedelta(hours=hours) if status != "in_field" else None,
            "check_in_location": {"lat": lat, "lng": 78.5}, "check_out_location": None,
            "status": status, "hours": hours, "surveys": surveys}


def test_attendance_summary_for_stipends():
    rows = [_row("Asha", date(2026, 12, 15), 8), _row("Asha", date(2026, 12, 16), 6.5, "auto_closed", 3),
            _row("Bala", date(2026, 12, 16), 4)]
    s = {a["surveyor"]["full_name"]: a for a in d.attendance_summary(rows)}
    assert s["Asha"]["days_present"] == 2 and s["Asha"]["total_hours"] == 14.5
    assert s["Asha"]["average_hours_per_day"] == 7.25 and s["Asha"]["days_not_checked_out"] == 1
    assert s["Asha"]["surveys"] == 4 and s["Bala"]["days_present"] == 1


def test_attendance_table_local_times_and_map_links():
    header, rows = d.attendance_table([_row("Asha", date(2026, 12, 16), 8)], "Asia/Kolkata")
    r = dict(zip(header, rows[0], strict=True))
    assert r["check_in"] == "2026-12-16 09:00" and r["check_out"] == "2026-12-16 17:00"
    assert r["check_in_map"] == "https://maps.google.com/?q=17.400000,78.500000"
    assert r["check_out_map"] == "" and r["hours"] == 8 and r["status"] == "checked_out"


def test_status():
    assert d.attendance_status(None, False) == "in_field"
    assert d.attendance_status(T0, True) == "auto_closed"
    assert d.attendance_status(T0, False) == "checked_out"
