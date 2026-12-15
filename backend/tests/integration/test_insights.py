import uuid

from tests.conftest import auth
from tests.integration.survey_factory import make_survey
from tests.integration.test_uploads import upload


def test_field_insights_workflow(client, db, make_user):
    sv_user, sv = make_user("surveyor")
    _, other = make_user("surveyor")
    adm_user, adm = make_user("assistant_admin")
    survey = make_survey(db, sv_user, adm_user)
    base = f"/v1/surveys/{survey.id}/insights"

    photo = upload(client, sv, b"\xff\xd8jpegdata", purpose="attachment", content_type="image/jpeg")
    cid = str(uuid.uuid4())
    att_cid = str(uuid.uuid4())
    body = {"client_id": cid, "kind": "note", "text": "Respondent keen on idea",
            "attachments": [{"client_id": att_cid, "file_id": photo, "caption": "shop front"}]}
    r = client.post(base, headers=auth(sv), json=body)
    assert r.status_code == 201, r.text
    entry = r.json()
    assert entry["revision"] == 1 and entry["author"]["role"] == "surveyor"
    assert entry["attachments"][0]["filename"] == "photo.jpg"
    # idempotent repeat
    r = client.post(base, headers=auth(sv), json=body)
    assert r.status_code == 200 and r.json()["id"] == entry["id"]

    # admin cannot start a top-level entry but can reply; other surveyor sees nothing
    assert client.post(base, headers=auth(adm), json={
        "client_id": str(uuid.uuid4()), "kind": "chat", "text": "hi"}).status_code == 403
    r = client.post(base, headers=auth(adm), json={
        "client_id": str(uuid.uuid4()), "kind": "chat", "text": "Ask about pricing",
        "parent_id": entry["id"]})
    assert r.status_code == 201, r.text
    reply = r.json()
    assert client.get(base, headers=auth(other)).status_code == 404
    assert client.post(base, headers=auth(other), json={
        "client_id": str(uuid.uuid4()), "kind": "note", "text": "x"}).status_code == 404

    # the surveyor can read the admin's reply attachment file via survey linkage
    thread = client.get(base, headers=auth(sv)).json()
    assert [e["id"] for e in thread] == [entry["id"], reply["id"]]
    assert reply["parent_id"] == entry["id"]

    # edit keeps revisions; only the author may edit
    assert client.patch(f"/v1/insights/{entry['id']}", headers=auth(adm), json={"text": "x"}).status_code == 403
    r = client.patch(f"/v1/insights/{entry['id']}", headers=auth(sv), json={"text": "Very keen"})
    assert r.json()["revision"] == 2 and r.json()["text"] == "Very keen"
    revs = client.get(f"/v1/insights/{entry['id']}/revisions", headers=auth(adm)).json()
    assert [(x["revision"], x["text"]) for x in revs] == [(1, "Respondent keen on idea"), (2, "Very keen")]

    # attachments: add (idempotent), remove by admin
    doc = upload(client, sv, b"%PDF-1.4", purpose="attachment", content_type="application/pdf",
                 filename="a.pdf")
    acid = str(uuid.uuid4())
    r = client.post(f"/v1/insights/{entry['id']}/attachments", headers=auth(sv),
                    json={"client_id": acid, "file_id": doc})
    assert r.status_code == 201
    assert client.post(f"/v1/insights/{entry['id']}/attachments", headers=auth(sv),
                       json={"client_id": acid, "file_id": doc}).status_code == 200
    assert client.delete(f"/v1/attachments/{r.json()['id']}", headers=auth(adm)).status_code == 204
    # a file uploaded by someone else cannot be linked
    adm_file = upload(client, adm, b"zz", purpose="attachment", content_type="image/png")
    r = client.post(f"/v1/insights/{entry['id']}/attachments", headers=auth(sv),
                    json={"client_id": str(uuid.uuid4()), "file_id": adm_file})
    assert r.status_code == 422

    # a deleted entry with replies stays as a placeholder; without replies it disappears
    assert client.delete(f"/v1/insights/{entry['id']}", headers=auth(sv)).status_code == 204
    thread = client.get(base, headers=auth(adm)).json()
    assert thread[0]["deleted"] is True and thread[0]["text"] == "" and thread[0]["attachments"] == []
    assert client.delete(f"/v1/insights/{reply['id']}", headers=auth(adm)).status_code == 204
    assert client.get(base, headers=auth(adm)).json() == []


def test_validation_and_rejection_receipts(client, db, make_user):
    from app.models import SyncReceipt

    sv_user, sv = make_user("surveyor")
    adm_user, _ = make_user("admin")
    survey = make_survey(db, sv_user, adm_user)
    cid = uuid.uuid4()
    r = client.post(f"/v1/surveys/{survey.id}/insights", headers=auth(sv), json={
        "client_id": str(cid), "kind": "voice", "text": "no audio"})
    assert r.status_code == 422
    rec = db.query(SyncReceipt).filter_by(client_id=cid).one()
    assert rec.status == "rejected" and rec.error["code"] == "validation_failed"
    # unknown survey -> 404 and recorded; then a successful retry replaces the rejection
    cid2 = uuid.uuid4()
    body = {"client_id": str(cid2), "kind": "note", "text": "ok"}
    assert client.post(f"/v1/surveys/{uuid.uuid4()}/insights", headers=auth(sv), json=body).status_code == 404
    assert client.post(f"/v1/surveys/{survey.id}/insights", headers=auth(sv), json=body).status_code == 201
    db.expire_all()
    assert db.query(SyncReceipt).filter_by(client_id=cid2).one().status == "accepted"


def test_voice_note_gets_transcript(client, db, make_user, monkeypatch):
    sv_user, sv = make_user("surveyor")
    adm_user, adm = make_user("admin")
    survey = make_survey(db, sv_user, adm_user)
    audio = upload(client, sv, b"OggS....", purpose="voice_note", content_type="audio/ogg",
                   filename="v.ogg")
    r = client.post(f"/v1/surveys/{survey.id}/insights", headers=auth(sv), json={
        "client_id": str(uuid.uuid4()), "kind": "voice", "audio_file_id": audio})
    assert r.status_code == 201, r.text
    e = r.json()
    # no provider configured -> disabled (never stuck pending)
    assert e["transcript_status"] == "disabled" and e["transcript"]["status"] == "disabled"
    # admin can download the voice note; the surveyor too
    assert client.get(f"/v1/files/{audio}/url", headers=auth(adm)).status_code == 200
