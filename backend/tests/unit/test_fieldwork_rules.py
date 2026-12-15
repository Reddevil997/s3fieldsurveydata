"""Unit tests for surveys, locations, sync, exports and audit domain rules."""

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest

from app.modules.audit.domain import may_read_audit
from app.modules.exports import domain as ex
from app.modules.identity.domain import Actor, Role
from app.modules.locations import domain as loc
from app.modules.surveys import domain as sv
from app.modules.sync.domain import Replay, replay_decision

TZ = "Asia/Kolkata"
NOW = datetime(2026, 12, 16, 6, 0, tzinfo=UTC)  # 11:30 IST
HERE = loc.LatLng(17.4375, 78.4482)


# ---- locations -----------------------------------------------------------------------------
def test_local_day_uses_configured_zone():
    assert loc.local_day(datetime(2026, 12, 15, 19, 0, tzinfo=UTC), TZ) == date(2026, 12, 16)
    start, end = loc.day_bounds(date(2026, 12, 16), TZ)
    assert start == datetime(2026, 12, 15, 18, 30, tzinfo=UTC) and end - start == timedelta(days=1)


@pytest.mark.parametrize("lat,lng,acc,at,src,ok", [
    (17.4, 78.5, 10, NOW, "periodic", True),
    (91, 78.5, 10, NOW, "periodic", False),
    (17.4, 181, 10, NOW, "periodic", False),
    (float("nan"), 78.5, 10, NOW, "periodic", False),
    (17.4, 78.5, -1, NOW, "periodic", False),
    (17.4, 78.5, None, NOW, "teleport", False),
    (17.4, 78.5, None, NOW + timedelta(hours=1), "periodic", False),
    (17.4, 78.5, None, NOW - timedelta(days=31), "periodic", False),
    (17.4, 78.5, None, NOW + timedelta(minutes=5), "periodic", True),
])
def test_point_problem(lat, lng, acc, at, src, ok):
    assert (loc.point_problem(lat, lng, acc, at, src, NOW) is None) is ok


def test_distance_haversine():
    assert loc.distance_m(HERE, HERE) == 0
    one_deg_lat = loc.distance_m(loc.LatLng(0, 0), loc.LatLng(1, 0))
    assert 111_000 < one_deg_lat < 111_400


def test_online_rule():
    assert loc.is_online(NOW - timedelta(seconds=119), NOW, 60)
    assert not loc.is_online(NOW - timedelta(seconds=121), NOW, 60)
    assert not loc.is_online(None, NOW, 60)


def test_auto_checkout_rule():
    day = date(2026, 12, 16)
    assert not loc.auto_checkout_due(day, datetime(2026, 12, 16, 14, 29, tzinfo=UTC), TZ, 20)
    assert loc.auto_checkout_due(day, datetime(2026, 12, 16, 14, 30, tzinfo=UTC), TZ, 20)
    late_check_in = datetime(2026, 12, 16, 15, 0, tzinfo=UTC)
    assert loc.auto_checkout_time(day, late_check_in, TZ, 20) == late_check_in
    assert loc.auto_checkout_time(day, NOW, TZ, 20) == datetime(2026, 12, 16, 14, 30, tzinfo=UTC)


def test_coverage_range():
    today = date(2026, 12, 16)
    assert loc.coverage_range(None, None, today) == (date(2026, 12, 10), today)
    with pytest.raises(ValueError):
        loc.coverage_range(today, today - timedelta(days=1), today)
    with pytest.raises(ValueError):
        loc.coverage_range(today - timedelta(days=40), today, today)


# ---- surveys -------------------------------------------------------------------------------
def test_respondent_code():
    assert sv.respondent_code(1) == "R-000001" and sv.respondent_code(123456) == "R-123456"


def test_assignment_covers():
    d = date(2026, 12, 16)
    assert sv.assignment_covers(True, None, None, d)
    assert not sv.assignment_covers(False, None, None, d)
    assert not sv.assignment_covers(True, d + timedelta(days=1), None, d)
    assert not sv.assignment_covers(True, None, d - timedelta(days=1), d)
    assert sv.assignment_covers(True, d, d, d)


def _ctx(**over):
    base = dict(project_status="active", assignment=(True, None, None), version_status="approved",
                version_project_matches=True, day=date(2026, 12, 16))
    base.update(over)
    return sv.SubmitContext(**base)


@pytest.mark.parametrize("over,kind", [
    ({}, None),
    ({"project_status": None}, "not_found"),
    ({"assignment": None}, "forbidden"),
    ({"assignment": (False, None, None)}, "forbidden"),
    ({"project_status": "closed"}, "conflict"),
    ({"version_status": None}, "not_found"),
    ({"version_project_matches": False}, "not_found"),
    ({"version_status": "retired"}, "conflict"),
    ({"version_status": "draft"}, "conflict"),
])
def test_submit_problems(over, kind):
    problems = sv.submit_problems(_ctx(**over))
    assert (problems[0]["kind"] if problems else None) == kind


def test_time_problems():
    assert sv.time_problems(NOW - timedelta(minutes=5), NOW, NOW) == []
    assert sv.time_problems(NOW, NOW - timedelta(minutes=5), NOW)[0]["field"] == "submitted_at"
    assert sv.time_problems(NOW, NOW + timedelta(hours=2), NOW)[0]["issue"] == "is in the future"


def test_language_problem():
    assert sv.language_problem("te", ["en", "te"], ["te", "hi", "en"]) is None
    assert sv.language_problem("hi", ["en", "te"], ["te", "hi", "en"])
    assert sv.language_problem("hi", None, ["te", "hi", "en"]) is None
    assert sv.language_problem("fr", None, ["te", "hi", "en"])


def test_profile_problems():
    assert sv.profile_problems({"age": "30", "area": None}, ["age", "area"]) == []
    assert sv.profile_problems({"phone": "1"}, ["age"])[0]["field"] == "respondent.profile.phone"
    assert sv.profile_problems({"age": {"x": 1}}, ["age"])
    assert sv.profile_problems({"age": "x" * 501}, ["age"])


def test_survey_flags():
    near = sv.TrailSample(loc.LatLng(17.4380, 78.4482), False)   # ~55 m away
    far = sv.TrailSample(loc.LatLng(17.4800, 78.4482), False)    # ~4.7 km away
    assert sv.survey_flags(None, False, [], 500) == ["no_location"]
    assert sv.survey_flags(HERE, False, [], 500) == []
    assert sv.survey_flags(HERE, False, [far], 500) == ["far_from_trail"]
    assert sv.survey_flags(HERE, False, [far, near], 500) == []
    assert sv.survey_flags(HERE, True, [near], 500) == ["mock_location"]
    assert sv.survey_flags(HERE, False, [sv.TrailSample(near.point, True)], 500) == ["mock_location"]


def test_survey_visibility():
    me = uuid.uuid4()
    assert sv.may_view(Actor(me, Role.SURVEYOR), me)
    assert not sv.may_view(Actor(me, Role.SURVEYOR), uuid.uuid4())
    for role in (Role.SUPERROOT, Role.ADMIN, Role.ASSISTANT_ADMIN):
        assert sv.may_view(Actor(me, role), uuid.uuid4())
    assert sv.may_delete(Actor(me, Role.ADMIN)) and sv.may_delete(Actor(me, Role.SUPERROOT))
    assert not sv.may_delete(Actor(me, Role.ASSISTANT_ADMIN))
    assert not sv.may_delete(Actor(me, Role.SURVEYOR))


# ---- sync ----------------------------------------------------------------------------------
def test_replay_decision():
    u, other = uuid.uuid4(), uuid.uuid4()
    assert replay_decision(None, None, None, u, "survey") == Replay.NEW
    assert replay_decision(u, "survey", "accepted", u, "survey") == Replay.RETURN_STORED
    assert replay_decision(u, "survey", "rejected", u, "survey") == Replay.RETRY
    assert replay_decision(other, "survey", "accepted", u, "survey") == Replay.FOREIGN
    assert replay_decision(u, "check_in", "accepted", u, "survey") == Replay.FOREIGN


# ---- exports -------------------------------------------------------------------------------
def test_export_table_layout_and_injection_guard():
    defs = [{"sections": [{"questions": [{"key": "a"}, {"key": "b"}]}]},
            {"sections": [{"questions": [{"key": "b"}, {"key": "c"}]}]}]
    assert ex.question_columns(defs) == ["a", "b", "c"]
    survey = {"survey_id": uuid.uuid4(), "respondent_code": "R-000001", "surveyor_username": "sam",
              "surveyor_name": "Sam", "started_at": NOW, "submitted_at": NOW, "language": "te",
              "questionnaire_version": 2, "lat": 17.4, "lng": 78.5, "accuracy_m": None,
              "flags": ["no_location"], "profile": {"age": "+91"}, "answers": {"a": ["x", "y"], "c": "=1+1"}}
    header, rows = ex.build_table([survey], defs, ["age"], TZ)
    assert header == ex.FIXED_COLUMNS + ["respondent.age", "a", "b", "c"]
    row = dict(zip(header, rows[0], strict=True))
    assert row["a"] == "x; y" and row["b"] == "" and row["c"] == "'=1+1" and row["respondent.age"] == "'+91"
    assert row["submitted_at"] == "2026-12-16 11:30:00"
    assert ex.to_csv(header, rows).startswith("﻿".encode())
    assert ex.to_xlsx(header, rows, "Tea study")[:2] == b"PK"


def test_export_range_and_filename():
    assert ex.range_problem(date(2026, 1, 2), date(2026, 1, 1))
    assert ex.range_problem(date(2025, 1, 1), date(2026, 12, 1))
    assert ex.range_problem(None, None) is None
    assert ex.filename("Tea / Study!", "csv", NOW) == "tea---study-surveys-20261216-060000.csv"


def test_audit_superroot_only():
    for role, ok in ((Role.SUPERROOT, True), (Role.ADMIN, False), (Role.ASSISTANT_ADMIN, False),
                     (Role.SURVEYOR, False)):
        assert may_read_audit(Actor(uuid.uuid4(), role)) is ok
