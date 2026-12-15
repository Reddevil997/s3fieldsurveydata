import uuid

from app.core.config import get_settings
from app.modules.recordings import stt
from app.modules.recordings.service import RecordingsService
from tests.conftest import auth
from tests.integration.survey_factory import make_survey
from tests.integration.test_uploads import upload


class FakeProvider:
    name = "fake"

    def __init__(self, fail=False):
        self.fail = fail
        self.calls = []

    def transcribe(self, audio, content_type, language):
        self.calls.append((audio, content_type, language))
        if self.fail:
            raise stt.SttError("boom")
        return stt.SttResult(text="", language="te-IN", segments=[
            {"speaker": "1", "start": 1.5, "end": 3.0, "text": " రెండు "},
            {"speaker": "0", "start": 0.0, "end": 1.5, "text": "నమస్కారం"},
            {"start": 3.0, "end": 4.0, "text": "   "},
        ])


def test_recording_transcription_workflow(client, db, make_user, monkeypatch):
    monkeypatch.setattr(get_settings(), "stt_provider", "whisper")
    sv_user, sv = make_user("surveyor")
    _, other = make_user("surveyor")
    adm_user, adm = make_user("admin")
    survey = make_survey(db, sv_user, adm_user, language="te")
    audio = b"\x1aE\xdf\xa3webm-audio" * 10
    fid = upload(client, sv, audio, purpose="recording", content_type="audio/webm", filename="r.webm")
    body = {"client_id": str(uuid.uuid4()), "file_id": fid, "duration_seconds": 754.2,
            "started_at": "2026-12-16T10:00:00+05:30"}
    url = f"/v1/surveys/{survey.id}/recordings"
    assert client.post(url, headers=auth(other), json=body).status_code == 404
    assert client.post(url, headers=auth(adm), json=body).status_code == 403
    r = client.post(url, headers=auth(sv), json=body)
    assert r.status_code == 201, r.text
    rec = r.json()
    assert rec["transcript"]["status"] == "pending"
    assert client.post(url, headers=auth(sv), json=body).status_code == 200
    # an attachment-purpose file can't be a recording
    att = upload(client, sv, b"jpg", purpose="attachment", content_type="image/jpeg")
    assert client.post(url, headers=auth(sv), json={**body, "client_id": str(uuid.uuid4()),
                                                     "file_id": att}).status_code == 422

    fake = FakeProvider()
    svc = RecordingsService(db, get_settings(), provider=fake)
    assert svc.process_pending() == 1
    assert fake.calls == [(audio, "audio/webm", "te")]
    assert svc.process_pending() == 0

    lst = client.get(url, headers=auth(adm)).json()
    t = lst[0]["transcript"]
    assert t["status"] == "done" and t["language"] == "te"
    assert t["text"] == "నమస్కారం రెండు"
    assert [s["speaker"] for s in t["segments"]] == ["0", "1"]
    assert client.get(url, headers=auth(other)).status_code == 404
    tid = t["id"]
    assert client.get(f"/v1/transcripts/{tid}", headers=auth(sv)).json()["source"]["type"] == "recording"
    assert client.get(f"/v1/transcripts/{tid}", headers=auth(other)).status_code == 404

    # retry: admins only, re-queues; a failure is recorded with its error
    assert client.post(f"/v1/transcripts/{tid}/retry", headers=auth(sv)).status_code == 403
    r = client.post(f"/v1/transcripts/{tid}/retry", headers=auth(adm))
    assert r.json()["status"] == "pending"
    assert client.post(f"/v1/transcripts/{tid}/retry", headers=auth(adm)).status_code == 409
    RecordingsService(db, get_settings(), provider=FakeProvider(fail=True)).process_pending()
    t = client.get(f"/v1/transcripts/{tid}", headers=auth(adm)).json()
    assert t["status"] == "failed" and "boom" in t["error"]


def test_voice_note_transcription_updates_entry(client, db, make_user, monkeypatch):
    monkeypatch.setattr(get_settings(), "stt_provider", "sarvam")
    sv_user, sv = make_user("surveyor")
    adm_user, _ = make_user("admin")
    survey = make_survey(db, sv_user, adm_user, language="hi")
    audio = upload(client, sv, b"voice", purpose="voice_note", content_type="audio/mp4")
    r = client.post(f"/v1/surveys/{survey.id}/insights", headers=auth(sv), json={
        "client_id": str(uuid.uuid4()), "kind": "voice", "audio_file_id": audio})
    assert r.json()["transcript_status"] == "pending"
    RecordingsService(db, get_settings(), provider=FakeProvider()).process_pending()
    e = client.get(f"/v1/surveys/{survey.id}/insights", headers=auth(sv)).json()[0]
    assert e["transcript_status"] == "done" and e["transcript"]["text"] == "నమస్కారం రెండు"


def test_missing_provider_config_marks_disabled(client, db, make_user, monkeypatch):
    monkeypatch.setattr(get_settings(), "stt_provider", "whisper")
    monkeypatch.setattr(get_settings(), "stt_whisper_url", "")
    sv_user, sv = make_user("surveyor")
    adm_user, _ = make_user("admin")
    survey = make_survey(db, sv_user, adm_user)
    fid = upload(client, sv, b"a", purpose="recording", content_type="audio/webm")
    client.post(f"/v1/surveys/{survey.id}/recordings", headers=auth(sv),
                json={"client_id": str(uuid.uuid4()), "file_id": fid})
    RecordingsService(db, get_settings()).process_pending()
    t = client.get(f"/v1/surveys/{survey.id}/recordings", headers=auth(sv)).json()[0]["transcript"]
    assert t["status"] == "disabled" and "FS_STT_WHISPER_URL" in t["error"]
