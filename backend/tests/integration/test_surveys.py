import uuid
from datetime import date, timedelta

from app.models.questionnaires import QuestionnaireVersion, VersionStatus
from tests.conftest import auth
from tests.integration.fieldwork_fixtures import (
    assign,
    make_project,
    make_version,
    now_iso,
    setup_field,
    survey_body,
)


def test_submit_is_idempotent_and_visible(client, db, make_user):
    f = setup_field(db, make_user)
    body = survey_body(f)
    r = client.post("/v1/surveys", headers=auth(f["sv_tok"]), json=body)
    assert r.status_code == 201, r.text
    first = r.json()
    assert first["respondent_code"] == "R-000001"
    assert first["flags"] == []
    again = client.post("/v1/surveys", headers=auth(f["sv_tok"]), json=body)
    assert again.status_code == 200 and again.json() == first

    second = client.post("/v1/surveys", headers=auth(f["sv_tok"]), json=survey_body(f)).json()
    assert second["respondent_code"] == "R-000002"

    detail = client.get(f"/v1/surveys/{first['id']}", headers=auth(f["admin_tok"])).json()
    assert detail["answers"] == {"uses_product": "yes", "how_often": "daily"}
    assert detail["respondent_profile"] == {"age": "34", "area": "Ameerpet"}
    assert detail["location"]["lat"] == 17.4375 and detail["insights_count"] == 0
    assert detail["recordings"] == []
    db.expire_all()
    assert db.get(QuestionnaireVersion, f["version"].id).frozen is True

    page = client.get(f"/v1/surveys?project_id={f['project'].id}&limit=1", headers=auth(f["admin_tok"])).json()
    assert len(page["items"]) == 1 and page["next_cursor"]
    page2 = client.get(f"/v1/surveys?project_id={f['project'].id}&cursor={page['next_cursor']}",
                       headers=auth(f["admin_tok"])).json()
    assert len(page2["items"]) == 1 and page2["next_cursor"] is None
    assert {page["items"][0]["id"], page2["items"][0]["id"]} == {first["id"], second["id"]}

    receipts = client.get("/v1/sync/receipts", headers=auth(f["sv_tok"])).json()["items"]
    assert {r["client_id"] for r in receipts} >= {body["client_id"]}
    st = client.post("/v1/sync/status", headers=auth(f["sv_tok"]),
                     json={"client_ids": [body["client_id"], str(uuid.uuid4())]}).json()
    assert [s["status"] for s in st] == ["accepted", "unknown"]
    assert st[0]["server_id"] == first["id"]


def test_answers_revalidated_and_rejection_recorded(client, db, make_user):
    f = setup_field(db, make_user)
    body = survey_body(f, answers={"uses_product": "no", "how_often": "daily"})
    r = client.post("/v1/surveys", headers=auth(f["sv_tok"]), json=body)
    assert r.status_code == 422
    assert any(d["field"] == "answers.how_often" for d in r.json()["error"]["details"])
    rejected = client.get("/v1/sync/receipts?status=rejected", headers=auth(f["sv_tok"])).json()["items"]
    assert rejected[0]["client_id"] == body["client_id"]
    assert rejected[0]["error"]["code"] == "validation_failed"

    # The same client_id can be retried once fixed, and then it is accepted.
    body["answers"] = {"uses_product": "no"}
    assert client.post("/v1/surveys", headers=auth(f["sv_tok"]), json=body).status_code == 201
    st = client.post("/v1/sync/status", headers=auth(f["sv_tok"]), json={"client_ids": [body["client_id"]]})
    assert st.json()[0]["status"] == "accepted"

    bad_profile = survey_body(f, respondent={"profile": {"phone": "999"}})
    assert client.post("/v1/surveys", headers=auth(f["sv_tok"]), json=bad_profile).status_code == 422


def test_only_assigned_surveyors_and_approved_version(client, db, make_user):
    f = setup_field(db, make_user)
    other, other_tok = make_user("surveyor")
    assert client.post("/v1/surveys", headers=auth(other_tok), json=survey_body(f)).status_code == 403
    # Admins do not collect.
    assert client.post("/v1/surveys", headers=auth(f["admin_tok"]), json=survey_body(f)).status_code == 403

    draft = make_version(db, f["project"], f["admin"].id, status=VersionStatus.DRAFT)
    retired = make_version(db, f["project"], f["admin"].id, status=VersionStatus.RETIRED)
    db.commit()
    for v in (draft, retired):
        r = client.post("/v1/surveys", headers=auth(f["sv_tok"]),
                        json=survey_body(f, questionnaire_version_id=str(v.id)))
        assert r.status_code == 409, r.text

    # A version from another project is not accepted.
    p2 = make_project(db, f["admin"].id, name="Other")
    v2 = make_version(db, p2, f["admin"].id)
    db.commit()
    r = client.post("/v1/surveys", headers=auth(f["sv_tok"]), json=survey_body(f, questionnaire_version_id=str(v2.id)))
    assert r.status_code == 404

    # Assignment that ended yesterday no longer allows submissions.
    p3 = make_project(db, f["admin"].id, name="Ended")
    assign(db, p3, f["sv"].id, f["admin"].id, ends_on=date.today() - timedelta(days=2))
    v3 = make_version(db, p3, f["admin"].id)
    db.commit()
    r = client.post("/v1/surveys", headers=auth(f["sv_tok"]),
                    json=survey_body(f, project_id=str(p3.id), questionnaire_version_id=str(v3.id)))
    assert r.status_code == 403

    # Another user's client_id cannot be replayed.
    body = survey_body(f)
    assert client.post("/v1/surveys", headers=auth(f["sv_tok"]), json=body).status_code == 201
    assign(db, f["project"], other.id, f["admin"].id)
    db.commit()
    assert client.post("/v1/surveys", headers=auth(other_tok), json=body).status_code == 409


def test_location_flags(client, db, make_user):
    f = setup_field(db, make_user)
    tok = auth(f["sv_tok"])
    r = client.post("/v1/surveys", headers=tok, json=survey_body(f, location=None)).json()
    assert r["flags"] == ["no_location"]

    # Trail point 5 km away within ±30 minutes: survey is far from the trail.
    client.post("/v1/locations/batch", headers=tok, json={"points": [
        {"client_id": str(uuid.uuid4()), "recorded_at": now_iso(-5), "lat": 17.48, "lng": 78.45,
         "accuracy_m": 10, "source": "periodic"}]})
    r = client.post("/v1/surveys", headers=tok, json=survey_body(f)).json()
    assert r["flags"] == ["far_from_trail"]

    # A near trail point clears the flag; a mocked survey position raises mock_location.
    client.post("/v1/locations/batch", headers=tok, json={"points": [
        {"client_id": str(uuid.uuid4()), "recorded_at": now_iso(-3), "lat": 17.4376, "lng": 78.4483,
         "source": "periodic"}]})
    loc = {"lat": 17.4375, "lng": 78.4482, "accuracy_m": 5, "mocked": True}
    r = client.post("/v1/surveys", headers=tok, json=survey_body(f, location=loc)).json()
    assert r["flags"] == ["mock_location"]


def test_visibility_and_delete(client, db, make_user):
    f = setup_field(db, make_user)
    sid = client.post("/v1/surveys", headers=auth(f["sv_tok"]), json=survey_body(f)).json()["id"]
    other, other_tok = make_user("surveyor")
    _, asst_tok = make_user("assistant_admin")
    assert client.get(f"/v1/surveys/{sid}", headers=auth(other_tok)).status_code == 404
    assert client.get(f"/v1/surveys/{sid}", headers=auth(f["sv_tok"])).status_code == 200
    assert client.get("/v1/surveys", headers=auth(other_tok)).json()["items"] == []
    assert client.get(f"/v1/surveys?surveyor_id={f['sv'].id}", headers=auth(other_tok)).status_code == 403
    assert len(client.get("/v1/surveys", headers=auth(f["sv_tok"])).json()["items"]) == 1
    assert client.delete(f"/v1/surveys/{sid}", headers=auth(asst_tok)).status_code == 403
    assert client.delete(f"/v1/surveys/{sid}", headers=auth(f["sv_tok"])).status_code == 403
    assert client.delete(f"/v1/surveys/{sid}", headers=auth(f["admin_tok"])).status_code == 204
    assert client.get(f"/v1/surveys/{sid}", headers=auth(f["admin_tok"])).status_code == 404


def test_future_times_rejected(client, db, make_user):
    f = setup_field(db, make_user)
    r = client.post("/v1/surveys", headers=auth(f["sv_tok"]),
                    json=survey_body(f, submitted_at=now_iso(120)))
    assert r.status_code == 422
