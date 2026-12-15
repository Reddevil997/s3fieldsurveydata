"""Workflows: draft → submit → approve/reject, versioning, retirement, surveyor view, freezing."""

import copy

from tests.conftest import auth
from tests.unit.test_questionnaire_rules import VALID


def _setup(client, make_user):
    _, adm = make_user("admin")
    sv, svtok = make_user("surveyor")
    p = client.post("/v1/projects", headers=auth(adm), json={"name": "P"}).json()
    client.patch(f"/v1/projects/{p['id']}", headers=auth(adm), json={"status": "active"})
    client.post(f"/v1/projects/{p['id']}/assignments", headers=auth(adm), json={"surveyor_ids": [str(sv.id)]})
    return adm, svtok, p["id"]


def test_validate_endpoint(client, make_user):
    _, adm = make_user("assistant_admin")
    _, sv = make_user("surveyor")
    r = client.post("/v1/questionnaires/validate", headers=auth(adm), json={"definition": VALID})
    assert r.json() == {"valid": True, "errors": []}
    r = client.post("/v1/questionnaires/validate", headers=auth(adm), json={"definition": {"schema": 1}})
    assert r.json()["valid"] is False and r.json()["errors"][0]["path"] == "sections"
    assert client.post("/v1/questionnaires/validate", headers=auth(sv), json={"definition": VALID}).status_code == 403


def test_full_approval_workflow(client, make_user):
    adm, svtok, pid = _setup(client, make_user)
    _, asst = make_user("assistant_admin")
    bad = client.post(f"/v1/projects/{pid}/questionnaires", headers=auth(adm),
                      json={"title": "Q", "definition": {"schema": 1, "sections": []}})
    assert bad.status_code == 422 and bad.json()["error"]["details"][0]["field"] == "definition.sections"
    r = client.post(f"/v1/projects/{pid}/questionnaires", headers=auth(adm),
                    json={"title": "Main", "definition": VALID, "notes": "first"})
    assert r.status_code == 201, r.text
    q = r.json()
    v1 = q["versions"][0]
    assert v1["status"] == "draft" and v1["version"] == 1 and v1["source"] == "manual"
    assert client.get(f"/v1/projects/{pid}/active-questionnaire", headers=auth(svtok)).status_code == 404

    # edit draft
    d2 = copy.deepcopy(VALID)
    d2["sections"][0]["title"]["en"] = "Edited"
    r = client.put(f"/v1/questionnaire-versions/{v1['id']}", headers=auth(adm), json={"definition": d2})
    assert r.json()["definition"]["sections"][0]["title"]["en"] == "Edited"
    # surveyors cannot approve; reject needs pending
    assert client.post(f"/v1/questionnaire-versions/{v1['id']}/submit", headers=auth(svtok)).status_code == 403
    assert client.post(f"/v1/questionnaire-versions/{v1['id']}/reject", headers=auth(adm),
                       json={"reason": "x"}).status_code == 409
    assert client.post(f"/v1/questionnaire-versions/{v1['id']}/submit", headers=auth(adm)).json()["status"] == \
        "pending_approval"
    # pending cannot be edited
    assert client.put(f"/v1/questionnaire-versions/{v1['id']}", headers=auth(adm),
                      json={"definition": VALID}).status_code == 409
    r = client.post(f"/v1/questionnaire-versions/{v1['id']}/reject", headers=auth(asst), json={"reason": "Fix Q3"})
    assert r.json()["status"] == "draft" and "Fix Q3" in r.json()["notes"]
    client.post(f"/v1/questionnaire-versions/{v1['id']}/submit", headers=auth(adm))
    r = client.post(f"/v1/questionnaire-versions/{v1['id']}/approve", headers=auth(asst))
    assert r.status_code == 200 and r.json()["status"] == "approved" and r.json()["approved_by"]
    assert client.post(f"/v1/questionnaire-versions/{v1['id']}/approve", headers=auth(asst)).status_code == 409
    act = client.get(f"/v1/projects/{pid}/active-questionnaire", headers=auth(svtok))
    assert act.status_code == 200 and act.json()["id"] == v1["id"]
    assert client.get(f"/v1/questionnaire-versions/{v1['id']}", headers=auth(svtok)).status_code == 200

    # new version; approving it retires v1
    r = client.post(f"/v1/questionnaires/{q['id']}/versions", headers=auth(adm),
                    json={"definition": VALID, "source": "claude", "notes": "AI"})
    v2 = r.json()
    assert r.status_code == 201 and v2["version"] == 2 and v2["source"] == "claude"
    assert client.get(f"/v1/questionnaire-versions/{v2['id']}", headers=auth(svtok)).status_code == 404
    client.post(f"/v1/questionnaire-versions/{v2['id']}/approve", headers=auth(adm))
    detail = client.get(f"/v1/questionnaires/{q['id']}", headers=auth(adm)).json()
    assert [v["status"] for v in detail["versions"]] == ["retired", "approved"]
    assert detail["approved_version"]["id"] == v2["id"] and detail["latest_version"]["version"] == 2
    assert client.get(f"/v1/projects/{pid}/active-questionnaire", headers=auth(svtok)).json()["id"] == v2["id"]

    # a second questionnaire approved in the same project becomes the only active one
    q2 = client.post(f"/v1/projects/{pid}/questionnaires", headers=auth(adm),
                     json={"title": "Alt", "definition": VALID}).json()
    client.post(f"/v1/questionnaire-versions/{q2['versions'][0]['id']}/approve", headers=auth(adm))
    lst = client.get(f"/v1/projects/{pid}/questionnaires", headers=auth(adm)).json()["items"]
    approved = [i for i in lst if i["approved_version"]]
    assert [i["id"] for i in approved] == [q2["id"]]
    assert client.get(f"/v1/projects/{pid}/questionnaires", headers=auth(svtok)).status_code == 403


def test_unassigned_surveyor_and_frozen(client, make_user, db):
    adm, svtok, pid = _setup(client, make_user)
    _, other = make_user("surveyor")
    q = client.post(f"/v1/projects/{pid}/questionnaires", headers=auth(adm),
                    json={"title": "Main", "definition": VALID}).json()
    vid = q["versions"][0]["id"]
    assert client.get(f"/v1/projects/{pid}/active-questionnaire", headers=auth(other)).status_code == 404

    from app.modules.questionnaires.service import QuestionnaireService
    svc = QuestionnaireService(db)
    svc.mark_frozen(vid)
    db.commit()
    assert client.get(f"/v1/questionnaire-versions/{vid}", headers=auth(adm)).json()["frozen"] is True
    # a frozen version can never be edited
    assert client.put(f"/v1/questionnaire-versions/{vid}", headers=auth(adm),
                      json={"definition": VALID}).status_code == 409
