import uuid

from tests.conftest import auth
from tests.integration.survey_factory import make_survey


def test_impressions_workflow(client, db, make_user):
    sv_user, sv = make_user("surveyor")
    adm_user, adm = make_user("admin")
    _, asst = make_user("assistant_admin")
    survey = make_survey(db, sv_user, adm_user)
    body = {"project_id": str(survey.project_id), "survey_id": str(survey.id), "scope": "survey",
            "summary": "Interested; worried about price", "structured": {"interest": "high"}}
    assert client.post("/v1/impressions", headers=auth(sv), json=body).status_code == 403
    r = client.post("/v1/impressions", headers=auth(adm), json=body)
    assert r.status_code == 201, r.text
    imp = r.json()
    assert imp["via"] == "app" and imp["reviewed_at"] is None and imp["created_by"]["id"] == str(adm_user.id)

    proj = {"project_id": str(survey.project_id), "scope": "project", "summary": "Overall positive"}
    assert client.post("/v1/impressions", headers=auth(asst), json=proj).status_code == 201
    bad = client.post("/v1/impressions", headers=auth(adm), json={**proj, "survey_id": str(survey.id)})
    assert bad.status_code == 422
    bad = client.post("/v1/impressions", headers=auth(adm), json={**body, "project_id": str(uuid.uuid4())})
    assert {d["field"] for d in bad.json()["error"]["details"]} >= {"project_id", "survey_id"}

    r = client.get("/v1/impressions?reviewed=false", headers=auth(asst)).json()
    assert len(r["items"]) == 2
    r = client.post(f"/v1/impressions/{imp['id']}/review", headers=auth(asst)).json()
    assert r["reviewed_by"]["full_name"] and r["reviewed_at"]
    assert len(client.get("/v1/impressions?reviewed=false", headers=auth(adm)).json()["items"]) == 1
    assert len(client.get(f"/v1/impressions?survey_id={survey.id}", headers=auth(adm)).json()["items"]) == 1
    assert client.get("/v1/impressions", headers=auth(sv)).status_code == 403
