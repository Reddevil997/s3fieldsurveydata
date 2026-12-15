import uuid
from datetime import UTC, date, datetime, timedelta

from app.core.config import get_settings
from app.models.locations import WorkDay
from app.modules.locations.service import LocationService
from tests.conftest import auth
from tests.integration.fieldwork_fixtures import now_iso, setup_field, survey_body

HYD = {"lat": 17.385, "lng": 78.4867, "accuracy_m": 15}


def _pt(minutes=-1, **over):
    p = {"client_id": str(uuid.uuid4()), "recorded_at": now_iso(minutes), "lat": 17.4, "lng": 78.5,
         "accuracy_m": 20, "source": "periodic"}
    p.update(over)
    return p


def test_work_day_check_in_out_idempotent(client, make_user):
    _, tok = make_user("surveyor")
    h = auth(tok)
    assert client.get("/v1/workdays/current", headers=h).status_code == 404
    body = {"client_id": str(uuid.uuid4()), "at": now_iso(-5), "location": HYD}
    r = client.post("/v1/workdays/check-in", headers=h, json=body)
    assert r.status_code == 201, r.text
    wd = r.json()
    assert wd["check_in_location"]["lat"] == HYD["lat"] and wd["checked_out_at"] is None
    assert client.post("/v1/workdays/check-in", headers=h, json=body).json() == wd
    assert client.post("/v1/workdays/check-in", headers=h, json=body).status_code == 200
    assert client.get("/v1/workdays/current", headers=h).json()["id"] == wd["id"]

    out = {"client_id": str(uuid.uuid4()), "at": now_iso(-1), "location": HYD}
    r = client.post("/v1/workdays/check-out", headers=h, json=out)
    assert r.status_code == 201 and r.json()["checked_out_at"]
    assert client.post("/v1/workdays/check-out", headers=h, json=out).status_code == 200
    assert client.get("/v1/workdays/current", headers=h).status_code == 404
    # A second check-out with a new client_id has nothing to close.
    r = client.post("/v1/workdays/check-out", headers=h, json={"client_id": str(uuid.uuid4()), "at": now_iso()})
    assert r.status_code == 409
    # Checking in again the same day re-opens the day.
    r = client.post("/v1/workdays/check-in", headers=h,
                    json={"client_id": str(uuid.uuid4()), "at": now_iso(), "location": HYD})
    assert r.json()["id"] == wd["id"] and r.json()["checked_out_at"] is None


def test_admins_cannot_check_in(client, make_user):
    _, tok = make_user("admin")
    r = client.post("/v1/workdays/check-in", headers=auth(tok),
                    json={"client_id": str(uuid.uuid4()), "at": now_iso(), "location": HYD})
    assert r.status_code == 403


def test_location_batch_accepts_dedupes_rejects(client, make_user):
    _, tok = make_user("surveyor")
    h = auth(tok)
    good = _pt()
    bad_future = _pt(minutes=60)
    bad_coords = _pt(lat=95)
    r = client.post("/v1/locations/batch", headers=h, json={"points": [good, bad_future]})
    assert r.status_code == 200, r.text
    assert r.json()["accepted"] == [good["client_id"]]
    assert r.json()["rejected"][0]["client_id"] == bad_future["client_id"]
    r = client.post("/v1/locations/batch", headers=h, json={"points": [good, good]}).json()
    assert r["duplicates"] == [good["client_id"], good["client_id"]] and r["accepted"] == []
    r = client.post("/v1/locations/batch", headers=h, json={"points": [bad_coords]}).json()
    assert r["rejected"][0]["error"].startswith("lat")


def test_live_history_coverage(client, db, make_user):
    f = setup_field(db, make_user)
    h = auth(f["sv_tok"])
    client.post("/v1/workdays/check-in", headers=h,
                json={"client_id": str(uuid.uuid4()), "at": now_iso(-30), "location": HYD})
    client.post("/v1/locations/batch", headers=h, json={"points": [_pt(-20), _pt(-10, lat=17.41)]})
    client.post("/v1/surveys", headers=h, json=survey_body(f, location={"lat": 17.41, "lng": 78.5}))

    live = client.get("/v1/locations/live", headers=auth(f["admin_tok"])).json()
    assert len(live) == 1
    me = live[0]
    assert me["surveyor"]["id"] == str(f["sv"].id) and me["online"] and me["checked_in"]
    assert client.get("/v1/locations/live", headers=h).status_code == 403

    today = datetime.now(UTC).astimezone(__import__("zoneinfo").ZoneInfo("Asia/Kolkata")).date()
    hist = client.get(f"/v1/locations/history?date={today}", headers=h).json()
    assert [p["source"] for p in hist["points"]] == ["check_in", "periodic", "periodic", "survey"]
    assert len(hist["surveys"]) == 1 and hist["work_day"]["day"] == today.isoformat()
    other, other_tok = make_user("surveyor")
    assert client.get(f"/v1/locations/history?date={today}&surveyor_id={f['sv'].id}",
                      headers=auth(other_tok)).status_code == 403
    adm = client.get(f"/v1/locations/history?date={today}&surveyor_id={f['sv'].id}",
                     headers=auth(f["admin_tok"])).json()
    assert len(adm["points"]) == 4

    cov = client.get(f"/v1/locations/coverage?project_id={f['project'].id}", headers=auth(f["admin_tok"])).json()
    kinds = sorted(x["properties"]["kind"] for x in cov["features"])
    assert cov["type"] == "FeatureCollection" and kinds == ["survey", "trail"]
    trail = next(x for x in cov["features"] if x["properties"]["kind"] == "trail")
    assert trail["geometry"]["type"] == "LineString" and len(trail["geometry"]["coordinates"]) == 4
    r = client.get(f"/v1/locations/coverage?from={today}&to={today - timedelta(days=1)}",
                   headers=auth(f["admin_tok"]))
    assert r.status_code == 422


def test_auto_checkout_closes_past_days(db, make_user, client):
    sv, tok = make_user("surveyor")
    yesterday = date.today() - timedelta(days=3)
    db.add(WorkDay(client_id=uuid.uuid4(), surveyor_id=sv.id, day=yesterday,
                   checked_in_at=datetime.now(UTC) - timedelta(days=3)))
    db.commit()
    assert LocationService(db, get_settings()).auto_checkout() == 1
    db.expire_all()
    wd = db.query(WorkDay).one()
    assert wd.auto_closed and wd.checked_out_at is not None
    assert LocationService(db, get_settings()).auto_checkout() == 0
