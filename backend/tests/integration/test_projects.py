"""Workflows: project lifecycle, assignments and surveyor visibility, documents, stats."""

import uuid
from datetime import date, timedelta

from tests.conftest import auth


def _project(client, tok, **kw):
    body = {"name": "Tea habits", "brief": "b", "target_audience": "t", "goals": "g", "target_count": 50,
            "respondent_fields": ["age", "area"], **kw}
    r = client.post("/v1/projects", headers=auth(tok), json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_project_crud_by_all_admin_roles(client, make_user):
    for role in ("superroot", "admin", "assistant_admin"):
        _, tok = make_user(role)
        p = _project(client, tok)
        assert p["status"] == "draft" and p["respondent_fields"] == ["age", "area"]
        r = client.patch(f"/v1/projects/{p['id']}", headers=auth(tok), json={"status": "active", "name": "New"})
        assert r.status_code == 200 and r.json()["status"] == "active" and r.json()["name"] == "New"
    _, adm = make_user("admin")
    page = client.get("/v1/projects?status=active&limit=2", headers=auth(adm)).json()
    assert len(page["items"]) == 2 and page["next_cursor"]


def test_project_validation_and_delete_permissions(client, make_user):
    _, asst = make_user("assistant_admin")
    _, adm = make_user("admin")
    _, sv = make_user("surveyor")
    r = client.post("/v1/projects", headers=auth(adm), json={"name": "X", "respondent_fields": ["a", "A"]})
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "respondent_fields"
    assert client.post("/v1/projects", headers=auth(adm), json={"name": "  "}).status_code == 422
    assert client.post("/v1/projects", headers=auth(sv), json={"name": "X"}).status_code == 403
    p = _project(client, adm)
    assert client.delete(f"/v1/projects/{p['id']}", headers=auth(asst)).status_code == 403
    assert client.delete(f"/v1/projects/{p['id']}", headers=auth(adm)).status_code == 204
    assert client.get(f"/v1/projects/{p['id']}", headers=auth(adm)).status_code == 404


def test_assignments_control_surveyor_visibility(client, make_user):
    _, adm = make_user("admin")
    sv, svtok = make_user("surveyor")
    sv2, _ = make_user("surveyor")
    other_admin, _ = make_user("admin")
    p = _project(client, adm)
    pid = p["id"]
    url = f"/v1/projects/{pid}/assignments"
    # only active surveyors can be assigned
    r = client.post(url, headers=auth(adm), json={"surveyor_ids": [str(other_admin.id)]})
    assert r.status_code == 422
    r = client.post(url, headers=auth(adm), json={"surveyor_ids": [str(sv.id), str(sv2.id)]})
    assert r.status_code == 200 and len(r.json()["items"]) == 2
    # adding again is ignored
    r = client.post(url, headers=auth(adm), json={"surveyor_ids": [str(sv.id)]})
    assert len(r.json()["items"]) == 2
    # project still draft → surveyor does not see it
    assert client.get("/v1/projects", headers=auth(svtok)).json()["items"] == []
    assert client.get(f"/v1/projects/{pid}", headers=auth(svtok)).status_code == 404
    client.patch(f"/v1/projects/{pid}", headers=auth(adm), json={"status": "active"})
    items = client.get("/v1/projects", headers=auth(svtok)).json()["items"]
    assert [i["id"] for i in items] == [pid]
    assert client.get(f"/v1/projects/{pid}", headers=auth(svtok)).status_code == 200
    assert len(client.get(f"/v1/surveyors/{sv.id}/projects", headers=auth(svtok)).json()["items"]) == 1
    assert client.get(f"/v1/surveyors/{sv2.id}/projects", headers=auth(svtok)).status_code == 403
    # surveyors cannot manage or view assignments
    assert client.get(url, headers=auth(svtok)).status_code == 403
    assert client.post(url, headers=auth(svtok), json={"surveyor_ids": [str(sv.id)]}).status_code == 403
    # removal hides the project; re-adding re-activates
    assert client.delete(f"{url}/{sv.id}", headers=auth(adm)).status_code == 204
    assert client.delete(f"{url}/{sv.id}", headers=auth(adm)).status_code == 404
    assert client.get("/v1/projects", headers=auth(svtok)).json()["items"] == []
    rows = {a["surveyor"]["id"]: a for a in client.get(url, headers=auth(adm)).json()["items"]}
    assert rows[str(sv.id)]["active"] is False
    client.post(url, headers=auth(adm), json={"surveyor_ids": [str(sv.id)]})
    assert len(client.get("/v1/projects", headers=auth(svtok)).json()["items"]) == 1


def test_assignment_dates(client, make_user):
    _, adm = make_user("admin")
    sv, svtok = make_user("surveyor")
    p = _project(client, adm)
    client.patch(f"/v1/projects/{p['id']}", headers=auth(adm), json={"status": "active"})
    url = f"/v1/projects/{p['id']}/assignments"
    future = (date.today() + timedelta(days=5)).isoformat()
    r = client.post(url, headers=auth(adm), json={"surveyor_ids": [str(sv.id)], "starts_on": future,
                                                   "ends_on": date.today().isoformat()})
    assert r.status_code == 422
    client.post(url, headers=auth(adm), json={"surveyor_ids": [str(sv.id)], "starts_on": future})
    assert client.get("/v1/projects", headers=auth(svtok)).json()["items"] == []
    # admins still see the upcoming assignment
    assert len(client.get(f"/v1/surveyors/{sv.id}/projects", headers=auth(adm)).json()["items"]) == 1


def test_documents(client, make_user, db):
    from app.models.recordings import StoredFile

    admin, adm = make_user("admin")
    _, sv = make_user("surveyor")
    f = StoredFile(storage_key=f"k/{uuid.uuid4()}", filename="brief.pdf", content_type="application/pdf",
                   size_bytes=1234, owner_id=admin.id)
    db.add(f)
    db.commit()
    p = _project(client, adm)
    url = f"/v1/projects/{p['id']}/documents"
    assert client.post(url, headers=auth(adm), json={"title": "Brief", "file_id": str(uuid.uuid4())}).status_code == 422
    r = client.post(url, headers=auth(adm), json={"title": "Brief", "tags": ["Market ", "market", "Telugu"],
                                                  "file_id": str(f.id)})
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["tags"] == ["market", "telugu"] and doc["file"]["filename"] == "brief.pdf"
    assert client.get(url, headers=auth(sv)).status_code == 403
    assert len(client.get(f"{url}?tag=telugu", headers=auth(adm)).json()["items"]) == 1
    assert client.get(f"{url}?tag=other", headers=auth(adm)).json()["items"] == []
    r = client.patch(f"/v1/documents/{doc['id']}", headers=auth(adm), json={"title": "Brief v2", "tags": []})
    assert r.json()["title"] == "Brief v2" and r.json()["tags"] == []
    assert client.delete(f"/v1/documents/{doc['id']}", headers=auth(sv)).status_code == 403
    assert client.delete(f"/v1/documents/{doc['id']}", headers=auth(adm)).status_code == 204
    assert client.get(url, headers=auth(adm)).json()["items"] == []


def test_stats(client, make_user, db):
    from datetime import UTC, datetime

    from app.models.questionnaires import Questionnaire, QuestionnaireVersion
    from app.models.surveys import Respondent, Survey

    admin, adm = make_user("admin")
    sv, svtok = make_user("surveyor")
    p = _project(client, adm, target_count=10)
    q = Questionnaire(project_id=p["id"], title="Q", created_by_id=admin.id)
    db.add(q)
    db.flush()
    v = QuestionnaireVersion(questionnaire_id=q.id, version=1, definition={}, created_by_id=admin.id)
    db.add(v)
    db.flush()
    now = datetime.now(UTC)
    for i, when in enumerate([now, now, now - timedelta(days=3)]):
        r = Respondent(project_id=p["id"], code=f"R{i}")
        db.add(r)
        db.flush()
        db.add(Survey(client_id=uuid.uuid4(), project_id=p["id"], questionnaire_version_id=v.id,
                      surveyor_id=sv.id, respondent_id=r.id, started_at=when, submitted_at=when))
    db.commit()
    s = client.get(f"/v1/projects/{p['id']}/stats", headers=auth(adm)).json()
    assert s["target_count"] == 10
    assert s["surveys_total"] == 3 and s["surveys_today"] == 2
    assert s["by_surveyor"] == [{"surveyor_id": str(sv.id), "full_name": sv.full_name, "count": 3}]
    assert client.get(f"/v1/projects/{p['id']}/stats", headers=auth(svtok)).status_code == 403
