import json

import pytest

from app.core.config import Settings
from app.modules.recordings import stt


def cfg(**kw):
    return Settings(**kw)


def test_build_provider():
    assert stt.build_provider(cfg(stt_provider="none")).name == "none"
    with pytest.raises(stt.SttDisabled):
        stt.build_provider(cfg(stt_provider="sarvam", stt_api_key=""))
    with pytest.raises(stt.SttDisabled):
        stt.build_provider(cfg(stt_provider="whisper", stt_whisper_url=""))
    with pytest.raises(stt.SttDisabled):
        stt.build_provider(cfg(stt_provider="nope"))
    with pytest.raises(stt.SttDisabled):
        stt.NoneProvider().transcribe(b"", "audio/webm", None)


def test_whisper_adapter(monkeypatch):
    seen = {}

    def fake(url, body, headers, timeout, method=None):
        seen.update(url=url, body=body, headers=headers)
        return {"text": "hello there", "language": "english",
                "segments": [{"start": 0, "end": 1.2, "text": "hello"}, {"start": 1.2, "end": 2, "text": "there"}]}

    monkeypatch.setattr(stt, "_request", fake)
    p = stt.build_provider(cfg(stt_provider="whisper", stt_whisper_url="http://whisper:8000/"))
    r = p.transcribe(b"AUDIO", "audio/webm;codecs=opus", "en")
    assert seen["url"] == "http://whisper:8000/v1/audio/transcriptions"
    assert b'name="language"\r\n\r\nen' in seen["body"] and b"AUDIO" in seen["body"]
    assert b'filename="audio.webm"' in seen["body"]
    assert r.text == "hello there" and r.language == "en" and len(r.segments) == 2


def test_sarvam_adapter(monkeypatch):
    seen = {}

    def fake(url, body, headers, timeout, method=None):
        seen.update(url=url, body=body, headers=headers)
        return {"transcript": "నమస్కారం", "language_code": "te-IN"}

    monkeypatch.setattr(stt, "_request", fake)
    p = stt.build_provider(cfg(stt_provider="sarvam", stt_api_key="k"))
    r = p.transcribe(b"A", "audio/mp4", "te")
    assert seen["headers"]["api-subscription-key"] == "k"
    assert b"te-IN" in seen["body"] and b"saarika" in seen["body"]
    assert r.text == "నమస్కారం" and r.language == "te" and r.segments[0]["text"] == "నమస్కారం"


def test_google_adapter(monkeypatch):
    calls = []

    def fake(url, body, headers, timeout, method=None):
        calls.append((url, json.loads(body) if body else None))
        if "longrunningrecognize" in url:
            return {"name": "op1"}
        return {"done": True, "response": {"results": [
            {"alternatives": [{"transcript": "one"}], "resultEndTime": "2.5s", "languageCode": "hi-in"},
            {"alternatives": [{"transcript": "two"}], "resultEndTime": "4s"}]}}

    monkeypatch.setattr(stt, "_request", fake)
    p = stt.GoogleProvider(cfg(stt_provider="google", stt_api_key="k"), poll_seconds=0)
    r = p.transcribe(b"A", "audio/webm", "hi")
    conf = calls[0][1]["config"]
    assert conf["languageCode"] == "hi-IN" and conf["encoding"] == "WEBM_OPUS"
    assert "te-IN" in conf["alternativeLanguageCodes"]
    assert calls[1][0].endswith("/operations/op1?key=k")
    assert r.text == "one two" and r.language == "hi"
    assert r.segments[1]["start"] == 2.5 and r.segments[1]["end"] == 4.0
    with pytest.raises(stt.SttError):
        p.transcribe(b"A", "audio/mp4", "hi")
