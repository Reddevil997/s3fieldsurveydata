import csv
import io
import uuid

from app.core.config import get_settings
from app.models.recordings import StoredFile
from app.modules.files.service import FilesService
from tests.conftest import auth
from tests.integration.fieldwork_fixtures import now_iso, setup_field, survey_body


def test_dashboard_counts(client, db, make_user):
    f = setup_field(db, make_user)
    h = auth(f["sv_tok"])
    client.post("/v1/workdays/check-in", headers=h, json={
        "client_id": str(uuid.uuid4()), "at": now_iso(-5), "location": {"lat": 17.4, "lng": 78.5}})
    client.post("/v1/surveys", headers=h, json=survey_body(f))
    client.post("/v1/surveys", headers=h, json=survey_body(f, location=None))
    client.post("/v1/surveys", headers=h, json=survey_body(f, answers={}))  # rejected
    d = client.get("/v1/dashboard", headers=auth(f["admin_tok"])).json()
    assert d["surveys_today"] == 2 and d["surveys_total"] == 2 and d["flagged_today"] == 1
    assert d["active_projects"] == 1 and d["checked_in_now"] == 1 and d["unsynced_rejections"] == 1
    proj = next(p for p in d["by_project"] if p["project_id"] == str(f["project"].id))
    assert proj["surveys_total"] == 2 and proj["target_count"] == 10
    assert client.get("/v1/dashboard", headers=h).status_code == 403


def test_export_csv_and_xlsx(client, db, make_user):
    f = setup_field(db, make_user)
    h = auth(f["sv_tok"])
    client.post("/v1/surveys", headers=h, json=survey_body(
        f, answers={"uses_product": "yes", "how_often": "weekly", "comment": "=HYPERLINK(1)"}))
    client.post("/v1/surveys", headers=h, json=survey_body(f, answers={"uses_product": "no"}))
    r = client.post("/v1/exports", headers=auth(f["admin_tok"]),
                    json={"project_id": str(f["project"].id), "format": "csv"})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["rows"] == 2 and out["filename"].endswith(".csv")
    stored = db.get(StoredFile, uuid.UUID(out["file_id"]))
    data = FilesService(db, get_settings()).store.get(stored.storage_key) if hasattr(
        FilesService(db, get_settings()).store, "get") else None
    if data is not None:
        rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
        header = rows[0]
        assert header[-5:] == ["respondent.age", "respondent.area", "uses_product", "how_often", "comment"]
        assert "'=HYPERLINK(1)" in rows[1] + rows[2]
    url = client.get(f"/v1/files/{out['file_id']}/url", headers=auth(f["admin_tok"]))
    assert url.status_code == 200

    r = client.post("/v1/exports", headers=auth(f["admin_tok"]),
                    json={"project_id": str(f["project"].id), "format": "xlsx", "from": "2026-01-01"})
    assert r.status_code == 200 and r.json()["filename"].endswith(".xlsx")
    assert client.post("/v1/exports", headers=h, json={"project_id": str(f["project"].id)}).status_code == 403
    assert client.post("/v1/exports", headers=auth(f["admin_tok"]),
                       json={"project_id": str(uuid.uuid4())}).status_code == 404


def test_audit_superroot_only(client, db, make_user):
    f = setup_field(db, make_user)
    client.post("/v1/surveys", headers=auth(f["sv_tok"]), json=survey_body(f))
    _, root = make_user("superroot")
    r = client.get("/v1/audit?action=survey.&limit=5", headers=auth(root))
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    assert items and items[0]["action"] == "survey.submit" and items[0]["actor"]["id"] == str(f["sv"].id)
    assert client.get("/v1/audit", headers=auth(f["admin_tok"])).status_code == 403
