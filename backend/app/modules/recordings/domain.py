"""Recording and transcript rules. Pure Python."""

from datetime import datetime, timedelta

PENDING, DONE, FAILED, DISABLED = "pending", "done", "failed", "disabled"
STATUSES = frozenset({PENDING, DONE, FAILED, DISABLED})

# App language codes -> BCP-47 locale used by speech providers (Hyderabad: Telugu, Hindi, English).
LOCALES = {"te": "te-IN", "hi": "hi-IN", "en": "en-IN"}

STUCK_AFTER = timedelta(minutes=30)
MAX_DURATION_SECONDS = 6 * 3600


def initial_status(provider: str) -> str:
    """With no speech provider configured, transcripts are marked disabled (not left pending)."""
    return DISABLED if provider in ("", "none") else PENDING


def may_retry(status: str, updated_at: datetime, now: datetime) -> bool:
    """Admins may re-run any finished transcript; a pending one only once it looks stuck."""
    if status == PENDING:
        return now - updated_at >= STUCK_AFTER
    return status in STATUSES


def duration_problem(duration_seconds: float | None) -> str | None:
    if duration_seconds is None:
        return None
    if duration_seconds < 0 or duration_seconds > MAX_DURATION_SECONDS:
        return f"must be between 0 and {MAX_DURATION_SECONDS}"
    return None


def locale_for(language: str | None) -> str | None:
    return LOCALES.get((language or "").split("-")[0].lower()) if language else None


def app_language(code: str | None) -> str | None:
    """Map a provider language code (te-IN, 'te', 'telugu') back to the app's te|hi|en, if known."""
    if not code:
        return None
    c = code.strip().lower()
    names = {"telugu": "te", "hindi": "hi", "english": "en"}
    if c in names:
        return names[c]
    base = c.split("-")[0].split("_")[0]
    return base if base in LOCALES else base[:8] or None


def normalize_segments(raw: list[dict]) -> list[dict]:
    """Keep {speaker,start,end,text}; drop empty text; order by start time."""
    out = []
    for s in raw or []:
        text = str(s.get("text") or "").strip()
        if not text:
            continue
        start = s.get("start")
        end = s.get("end")
        out.append({
            "speaker": s.get("speaker"),
            "start": float(start) if start is not None else None,
            "end": float(end) if end is not None else None,
            "text": text,
        })
    out.sort(key=lambda s: (s["start"] is None, s["start"] or 0.0))
    return out


def join_text(segments: list[dict]) -> str:
    return " ".join(s["text"] for s in segments).strip()
