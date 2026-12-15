"""Upload and file rules. Pure Python (no web or persistence frameworks)."""

import re
from enum import StrEnum


class Purpose(StrEnum):
    RECORDING = "recording"
    ATTACHMENT = "attachment"
    VOICE_NOTE = "voice_note"
    DOCUMENT = "document"
    EXPORT = "export"  # server-generated only; never accepted from clients


CLIENT_PURPOSES = frozenset({Purpose.RECORDING, Purpose.ATTACHMENT, Purpose.VOICE_NOTE, Purpose.DOCUMENT})

_AUDIO = ("audio/",)
# MediaRecorder on Chrome/Android produces audio/webm; Safari on iPhone produces audio/mp4.
_AUDIO_EXTRA = frozenset({"video/webm", "video/mp4", "application/ogg"})
_OFFICE = frozenset({
    "application/pdf", "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.ms-excel", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.ms-powerpoint",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "application/rtf", "application/json", "text/csv",
})
_DOC_PREFIXES = ("text/", "image/")


def _base_type(content_type: str) -> str:
    return content_type.split(";", 1)[0].strip().lower()


def content_type_problem(purpose: Purpose, content_type: str) -> str | None:
    ct = _base_type(content_type)
    if not re.fullmatch(r"[a-z0-9.+-]+/[a-z0-9.+-]+", ct):
        return "not a valid MIME type"
    is_audio = ct.startswith(_AUDIO) or ct in _AUDIO_EXTRA
    if purpose in (Purpose.RECORDING, Purpose.VOICE_NOTE):
        return None if is_audio else "must be an audio file"
    if purpose == Purpose.DOCUMENT:
        return None if (ct in _OFFICE or ct.startswith(_DOC_PREFIXES)) else "unsupported document type"
    if purpose == Purpose.ATTACHMENT:
        ok = ct in _OFFICE or ct.startswith(_DOC_PREFIXES) or is_audio or ct.startswith("video/")
        return None if ok else "unsupported attachment type"
    return "purpose not accepted from clients"


def max_bytes_for(purpose: Purpose, max_upload_bytes: int, recording_max_upload_bytes: int) -> int:
    return recording_max_upload_bytes if purpose == Purpose.RECORDING else max_upload_bytes


def size_problem(purpose: Purpose, total_bytes: int, max_upload_bytes: int,
                 recording_max_upload_bytes: int) -> str | None:
    if total_bytes <= 0:
        return "must be greater than 0"
    limit = max_bytes_for(purpose, max_upload_bytes, recording_max_upload_bytes)
    if total_bytes > limit:
        return f"exceeds the {limit} byte limit for {purpose.value} files"
    return None


def chunk_problem(offset: int, received_bytes: int, chunk_len: int, total_bytes: int,
                  chunk_bytes: int) -> tuple[str, str] | None:
    """Return (kind, message) where kind is 'offset' (409) or 'invalid' (422), or None if ok."""
    if offset != received_bytes:
        return ("offset", f"expected offset {received_bytes}")
    if chunk_len == 0:
        return ("invalid", "empty chunk")
    if chunk_len > chunk_bytes:
        return ("invalid", f"chunk larger than {chunk_bytes} bytes")
    if offset + chunk_len > total_bytes:
        return ("invalid", "chunk extends past the declared total size")
    return None


def safe_filename(name: str) -> str:
    """Strip any path and control characters; keep a readable name for downloads."""
    name = name.replace("\\", "/").rsplit("/", 1)[-1]
    name = re.sub(r"[\x00-\x1f\x7f\"]", "", name).strip().strip(".")
    return (name or "file")[:300]


def may_read_file(*, is_admin: bool, is_owner: bool, linked_to_own_survey: bool,
                  in_assigned_project_documents: bool) -> bool:
    """Admins read every file. Others read files they uploaded, files attached to their own
    surveys (e.g. an admin's reply attachment) and documents of projects they are assigned to."""
    return is_admin or is_owner or linked_to_own_survey or in_assigned_project_documents


def parse_range(header: str | None, size: int) -> tuple[int, int] | None:
    """Parse a single HTTP byte range. Returns inclusive (start, end), or None for the whole file.
    Raises ValueError for an unsatisfiable or malformed range."""
    if not header:
        return None
    m = re.fullmatch(r"\s*bytes=(\d*)-(\d*)\s*", header)
    if not m or (m.group(1) == "" and m.group(2) == ""):
        raise ValueError("malformed range")
    if m.group(1) == "":
        length = int(m.group(2))
        if length == 0:
            raise ValueError("unsatisfiable range")
        return max(0, size - length), size - 1
    start = int(m.group(1))
    end = int(m.group(2)) if m.group(2) else size - 1
    if start >= size or end < start:
        raise ValueError("unsatisfiable range")
    return start, min(end, size - 1)
