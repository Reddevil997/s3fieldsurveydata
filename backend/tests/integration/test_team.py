"""Workflows: team performance page and the attendance log with its export."""

import csv
import io
import uuid

from openpyxl import load_workbook

from app.core.config import get_settings
from app.models.recordings import StoredFile
from app.modules.files.service import FilesService
from tests.conftest import auth
from tests.integration.fieldwork_fixtures import assign, now_iso, setup_field, survey_body

HYD = {"lat": 17.385, "lng": 78.4867, "accuracy_m": 15}


def _field_day(client, db, make_user):
    f = setup_field(db, make_user)
    h = auth(f["sv_tok"])
    assert client.post("/v1/workdays/check-in", headers=h, json={
        "client_id": str(uuid.uuid4()), "at": now_iso(-120), "location": HYD}).status_code == 201
    # Two good surveys and one with a mocked position (flagged).
    for _ in range(2):
        assert client.post("/v1/surveys", headers=h, json=survey_body(f)).status_code == 201
    mocked = survey_body(f, location={**HYD, "mocked": True})
    r = client.post("/v1/surveys", headers=h, json=mocked)
    assert r.status_code == 201 and "mock_location" in r.json()["flags"]
    # One rejected submission (required answer missing).
    bad = survey_body(f, answers={"uses_product": "yes"})
    assert client.post("/v1/surveys", headers=h, json=bad).status_code == 422
    assert client.post("/v1/workdays/check-out", headers=h, json={
        "client_id": str(uuid.uuid4()), "at": now_iso(-30), "location": HYD}).status_code == 201
    # A second surveyor who did nothing yet, assigned to the same project.
    idle, _ = make_user("surveyor", username="idle")
    assign(db, f["project"], idle.id, f["admin"].id)
    db.commit()
    return f, idle


def test_performance_counts_targets_and_ranking(client, db, make_user):
    f, idle = _field_day(client, db, make_user)
    _, root = make_user("superroot")
    assert client.patch("/v1/settings", headers=auth(root), json={"changes": {
        "surveyor_daily_target": 6, "surveyor_weekly_target": 30}}).status_code == 200

    r = client.get("/v1/team/performance", headers=auth(f["admin_tok"]))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["targets"] == {"daily": 6, "weekly": 30} and "from" in body
    rows = {x["surveyor"]["id"]: x for x in body["items"]}
    me = rows[str(f["sv"].id)]
    assert (me["surveys_today"], me["surveys_week"], me["surveys_total"]) == (3, 3, 3)
    assert me["flagged"] == 1 and me["valid_total"] == 2 and me["rejected"] == 1
    assert me["today_target_pct"] == 50.0 and me["week_target_pct"] == 10.0
    assert me["days_worked"] == 1 and me["total_target"] == 6
    assert 1.4 < me["hours_in_field"] < 1.6
    assert me["first_check_in_at"] == me["last_check_in_at"] == me["checked_in_today_at"]
    assert me["rank"] == 1 and rows[str(idle.id)]["rank"] == 2
    assert rows[str(idle.id)]["surveys_total"] == 0 and rows[str(idle.id)]["hours_in_field"] == 0

    # Filtering by another project counts no surveys for it.
    other = client.post("/v1/projects", headers=auth(f["admin_tok"]), json={
        "name": "Other", "brief": "", "target_audience": "", "goals": "", "target_count": 1,
        "respondent_fields": []}).json()
    r = client.get(f"/v1/team/performance?project_id={other['id']}", headers=auth(f["admin_tok"]))
    assert {x["surveyor"]["id"]: x["surveys_total"] for x in r.json()["items"]}[str(f["sv"].id)] == 0


def test_attendance_log_and_permissions(client, db, make_user):
    f, _ = _field_day(client, db, make_user)
    r = client.get("/v1/attendance", headers=auth(f["admin_tok"]))
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body["items"]) == 1
    row = body["items"][0]
    assert row["surveyor"]["id"] == str(f["sv"].id) and row["status"] == "checked_out"
    assert row["check_in_location"] == {"lat": HYD["lat"], "lng": HYD["lng"]}
    assert 1.4 < row["hours"] < 1.6 and row["surveys"] == 3
    assert body["summary"][0]["days_present"] == 1
    # Surveyors see neither page.
    assert client.get("/v1/attendance", headers=auth(f["sv_tok"])).status_code == 403
    assert client.get("/v1/team/performance", headers=auth(f["sv_tok"])).status_code == 403
    # Bad range.
    r = client.get("/v1/attendance?from=2026-12-10&to=2026-01-01", headers=auth(f["admin_tok"]))
    assert r.status_code == 422


def test_attendance_export_xlsx_and_csv(client, db, make_user):
    f, _ = _field_day(client, db, make_user)
    today = client.get("/v1/team/performance", headers=auth(f["admin_tok"])).json()["today"]
    for fmt in ("xlsx", "csv"):
        r = client.post("/v1/attendance/export", headers=auth(f["admin_tok"]),
                        json={"from": today, "to": today, "format": fmt})
        assert r.status_code == 200, r.text
        out = r.json()
        assert out["rows"] == 1 and out["filename"].endswith(f".{fmt}")
        stored = db.get(StoredFile, uuid.UUID(out["file_id"]))
        data = FilesService(db, get_settings()).store.read(stored.storage_key)
        if fmt == "csv":
            rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
            assert rows[0][0] == "date" and rows[1][1] == f["sv"].username and rows[1][-1] == "3"
        else:
            wb = load_workbook(io.BytesIO(data))
            assert wb.sheetnames == ["Attendance", "Summary"]
            summary = list(wb["Summary"].iter_rows(values_only=True))
            assert summary[1][0] == f["sv"].username and summary[1][2] == 1
    assert client.post("/v1/attendance/export", headers=auth(f["sv_tok"]),
                       json={"from": today, "to": today}).status_code == 403
    audit = client.get("/v1/audit?action=attendance.export", headers=auth(make_user("superroot")[1]))
    assert len(audit.json()["items"]) == 2
