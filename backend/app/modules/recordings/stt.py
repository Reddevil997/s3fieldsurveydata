"""Speech-to-text providers behind one interface, chosen by `FS_STT_PROVIDER`.

- `none`: transcription disabled (transcripts are marked `disabled`).
- `sarvam`: Sarvam AI speech-to-text REST API (Indian languages; `FS_STT_API_KEY`). The synchronous
  endpoint accepts short clips only (about 30 s); use `whisper` for long interview recordings.
- `google`: Google Cloud Speech-to-Text v1 `longrunningrecognize` with an API key, inline audio
  (about 10 MB), Telugu with Hindi/English as alternatives. Supports WEBM/OGG Opus, FLAC, WAV, MP3.
- `whisper`: a self-hosted OpenAI-compatible whisper server (`FS_STT_WHISPER_URL`, e.g.
  faster-whisper-server / speaches or whisper.cpp server) via `/v1/audio/transcriptions`.

Adapters use only the standard library (no extra dependency). They raise SttError on failure.
"""

from __future__ import annotations

import base64
import json
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from typing import Protocol

from app.core.config import Settings
from app.modules.recordings import domain


class SttError(Exception):
    pass


class SttDisabled(SttError):
    pass


@dataclass
class SttResult:
    text: str
    language: str | None = None
    segments: list[dict] = field(default_factory=list)


class SttProvider(Protocol):
    name: str

    def transcribe(self, audio: bytes, content_type: str, language: str | None) -> SttResult: ...


# ---- HTTP helpers ------------------------------------------------------------------------------

def _multipart(fields: dict[str, str], file_field: str, filename: str, content_type: str,
               data: bytes) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n".encode() + data + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def _request(url: str, body: bytes | None, headers: dict[str, str], timeout: int,
             method: str | None = None) -> dict:
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (configured URLs)
            return json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:500]
        raise SttError(f"HTTP {exc.code} from speech provider: {detail}") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise SttError(f"Speech provider unreachable or invalid response: {exc}") from exc


def _ext(content_type: str) -> str:
    ct = content_type.split(";")[0].strip().lower()
    return {"audio/webm": "webm", "video/webm": "webm", "audio/mp4": "m4a", "video/mp4": "mp4",
            "audio/mpeg": "mp3", "audio/ogg": "ogg", "application/ogg": "ogg", "audio/wav": "wav",
            "audio/x-wav": "wav", "audio/flac": "flac", "audio/aac": "aac"}.get(ct, "bin")


# ---- adapters ----------------------------------------------------------------------------------

class NoneProvider:
    name = "none"

    def transcribe(self, audio: bytes, content_type: str, language: str | None) -> SttResult:
        raise SttDisabled("No speech-to-text provider is configured")


class SarvamProvider:
    name = "sarvam"
    URL = "https://api.sarvam.ai/speech-to-text"

    def __init__(self, cfg: Settings):
        if not cfg.stt_api_key:
            raise SttDisabled("FS_STT_API_KEY is required for the sarvam provider")
        self.key = cfg.stt_api_key
        self.model = cfg.stt_model or "saarika:v2.5"
        self.timeout = cfg.stt_timeout_seconds

    def transcribe(self, audio: bytes, content_type: str, language: str | None) -> SttResult:
        fields = {"model": self.model, "language_code": domain.locale_for(language) or "unknown"}
        body, ctype = _multipart(fields, "file", f"audio.{_ext(content_type)}",
                                 content_type.split(";")[0], audio)
        data = _request(self.URL, body, {"api-subscription-key": self.key, "Content-Type": ctype},
                        self.timeout)
        text = str(data.get("transcript") or "").strip()
        segments = []
        diarized = (data.get("diarized_transcript") or {}).get("entries") or []
        for e in diarized:
            segments.append({"speaker": e.get("speaker_id"), "start": e.get("start_time_seconds"),
                             "end": e.get("end_time_seconds"), "text": e.get("transcript")})
        if not segments and text:
            segments = [{"speaker": None, "start": None, "end": None, "text": text}]
        return SttResult(text=text, language=domain.app_language(data.get("language_code")),
                         segments=segments)


class GoogleProvider:
    name = "google"
    BASE = "https://speech.googleapis.com/v1"
    ENCODINGS = {"webm": "WEBM_OPUS", "ogg": "OGG_OPUS", "flac": "FLAC", "wav": None, "mp3": "MP3"}

    def __init__(self, cfg: Settings, poll_seconds: float = 5.0):
        if not cfg.stt_api_key:
            raise SttDisabled("FS_STT_API_KEY is required for the google provider")
        self.key = cfg.stt_api_key
        self.model = cfg.stt_model or "default"
        self.timeout = cfg.stt_timeout_seconds
        self.poll = poll_seconds

    def transcribe(self, audio: bytes, content_type: str, language: str | None) -> SttResult:
        ext = _ext(content_type)
        if ext not in self.ENCODINGS:
            raise SttError(f"Google Speech-to-Text v1 cannot decode {content_type}; use whisper")
        primary = domain.locale_for(language) or "te-IN"
        config = {
            "languageCode": primary,
            "alternativeLanguageCodes": [loc for loc in domain.LOCALES.values() if loc != primary],
            "enableAutomaticPunctuation": True, "enableWordTimeOffsets": False, "model": self.model,
        }
        if enc := self.ENCODINGS[ext]:
            config["encoding"] = enc
        body = json.dumps({"config": config, "audio": {"content": base64.b64encode(audio).decode()}})
        op = _request(f"{self.BASE}/speech:longrunningrecognize?key={self.key}", body.encode(),
                      {"Content-Type": "application/json"}, self.timeout)
        deadline = time.monotonic() + self.timeout
        while not op.get("done"):
            if time.monotonic() > deadline:
                raise SttError("Google transcription timed out")
            time.sleep(self.poll)
            op = _request(f"{self.BASE}/operations/{op['name']}?key={self.key}", None, {}, 60)
        if "error" in op:
            raise SttError(f"Google transcription failed: {op['error'].get('message')}")
        segments, lang, prev_end = [], None, 0.0
        for r in (op.get("response") or {}).get("results", []):
            alt = (r.get("alternatives") or [{}])[0]
            end = float(str(r.get("resultEndTime", "0s")).rstrip("s") or 0)
            segments.append({"speaker": None, "start": prev_end, "end": end, "text": alt.get("transcript")})
            prev_end = end
            lang = lang or r.get("languageCode")
        segs = domain.normalize_segments(segments)
        return SttResult(text=domain.join_text(segs), language=domain.app_language(lang), segments=segs)


class WhisperProvider:
    name = "whisper"

    def __init__(self, cfg: Settings):
        if not cfg.stt_whisper_url:
            raise SttDisabled("FS_STT_WHISPER_URL is required for the whisper provider")
        self.url = cfg.stt_whisper_url.rstrip("/")
        if not self.url.endswith("/v1/audio/transcriptions"):
            self.url += "/v1/audio/transcriptions"
        self.key = cfg.stt_api_key
        self.model = cfg.stt_model or "whisper-1"
        self.timeout = cfg.stt_timeout_seconds

    def transcribe(self, audio: bytes, content_type: str, language: str | None) -> SttResult:
        fields = {"model": self.model, "response_format": "verbose_json"}
        if language:
            fields["language"] = language.split("-")[0]
        body, ctype = _multipart(fields, "file", f"audio.{_ext(content_type)}",
                                 content_type.split(";")[0], audio)
        headers = {"Content-Type": ctype}
        if self.key:
            headers["Authorization"] = f"Bearer {self.key}"
        data = _request(self.url, body, headers, self.timeout)
        segs = domain.normalize_segments([
            {"speaker": None, "start": s.get("start"), "end": s.get("end"), "text": s.get("text")}
            for s in data.get("segments") or []
        ])
        text = str(data.get("text") or "").strip() or domain.join_text(segs)
        return SttResult(text=text, language=domain.app_language(data.get("language")), segments=segs)


def build_provider(cfg: Settings) -> SttProvider:
    name = (cfg.stt_provider or "none").lower()
    if name == "none":
        return NoneProvider()
    if name == "sarvam":
        return SarvamProvider(cfg)
    if name == "google":
        return GoogleProvider(cfg)
    if name == "whisper":
        return WhisperProvider(cfg)
    raise SttDisabled(f"Unknown FS_STT_PROVIDER {name!r} (use none, sarvam, google or whisper)")
