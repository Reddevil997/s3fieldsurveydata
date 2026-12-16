"""Runtime settings rules: which settings Superroot may change from the app, and their bounds.

Infrastructure settings (database URL, public URL, storage, signing secrets, bootstrap account)
stay in the server's .env file and are never editable here. Pure Python: no FastAPI or SQLAlchemy.
"""

from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

LANGUAGES = ("te", "hi", "en")
STT_PROVIDERS = ("none", "sarvam", "google", "whisper")
MB = 1024 * 1024


@dataclass(frozen=True)
class Spec:
    group: str          # field | team | security | transcription | uploads
    kind: str           # int | str | choice | languages | timezone | url
    label: str
    help: str = ""
    min: int | None = None
    max: int | None = None
    choices: tuple[str, ...] = field(default_factory=tuple)
    secret: bool = False  # write-only: the value is never returned, only whether one is set
    unit: str = ""


SPECS: dict[str, Spec] = {
    # Field operations
    "location_interval_seconds": Spec("field", "int", "Location ping interval", "How often a checked-in phone records its position.", 30, 3600, unit="seconds"),
    "live_position_refresh_seconds": Spec("field", "int", "Live map refresh", "How often the admin map reloads live positions.", 10, 600, unit="seconds"),
    "auto_checkout_hour_local": Spec("field", "int", "Automatic check-out hour", "Open work days close after this local hour (0-23).", 0, 23, unit="hour"),
    "timezone": Spec("field", "timezone", "Timezone", "Used for work days, 'today' and the check-out hour, e.g. Asia/Kolkata."),
    "location_retention_days": Spec("field", "int", "Keep location history for", "", 1, 3650, unit="days"),
    "trail_distance_flag_meters": Spec("field", "int", "Far-from-trail flag distance", "A survey further than this from the surveyor's trail is flagged.", 50, 50000, unit="meters"),
    "languages": Spec("field", "languages", "Languages", "Languages offered in the app and questionnaires.", choices=LANGUAGES),
    # Team targets
    "surveyor_daily_target": Spec("team", "int", "Daily survey target per surveyor", "Shown on the Team page; 0 means no target.", 0, 1000, unit="surveys"),
    "surveyor_weekly_target": Spec("team", "int", "Weekly survey target per surveyor", "Monday to Sunday; 0 means no target.", 0, 10000, unit="surveys"),
    # Security
    "session_ttl_hours": Spec("security", "int", "Login session length", "Applies to new logins.", 1, 720, unit="hours"),
    "login_max_failures": Spec("security", "int", "Failed logins before lockout", "", 1, 100),
    "login_lockout_minutes": Spec("security", "int", "Lockout duration", "", 1, 1440, unit="minutes"),
    "password_min_length": Spec("security", "int", "Minimum password length", "Applies to new and changed passwords.", 6, 128, unit="characters"),
    # Transcription
    "stt_provider": Spec("transcription", "choice", "Speech-to-text provider", "'none' stores recordings without transcribing them.", choices=STT_PROVIDERS),
    "stt_api_key": Spec("transcription", "str", "Provider API key", "Stored on the server and never shown again. Leave empty to keep the current key.", max=4000, secret=True),
    "stt_whisper_url": Spec("transcription", "url", "Whisper server URL", "Only for the 'whisper' provider, e.g. http://whisper:8000"),
    "stt_model": Spec("transcription", "str", "Model override", "Optional, e.g. saarika:v2.5 or large-v3.", max=200),
    "stt_timeout_seconds": Spec("transcription", "int", "Transcription timeout", "", 30, 3600, unit="seconds"),
    # Uploads
    "max_upload_bytes": Spec("uploads", "int", "Maximum file size", "Photos, documents and attachments.", 1 * MB, 1024 * MB, unit="bytes"),
    "recording_max_upload_bytes": Spec("uploads", "int", "Maximum recording size", "", 1 * MB, 4096 * MB, unit="bytes"),
    "upload_chunk_bytes": Spec("uploads", "int", "Upload chunk size", "Smaller chunks upload more reliably on weak signal.", 256 * 1024, 50 * MB, unit="bytes"),
}

GROUPS = (
    ("field", "Field operations"),
    ("team", "Team targets"),
    ("security", "Security"),
    ("transcription", "Transcription"),
    ("uploads", "Upload limits"),
)


def _timezone_ok(name: str) -> bool:
    if name not in available_timezones():
        return False
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return False
    return True


def check(key: str, value: Any) -> tuple[Any, str | None]:
    """Validate one setting. Returns (normalised value, problem or None)."""
    spec = SPECS.get(key)
    if spec is None:
        return None, "not an editable setting"
    if spec.kind == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            return None, "must be a whole number"
        if spec.min is not None and value < spec.min:
            return None, f"must be at least {spec.min}"
        if spec.max is not None and value > spec.max:
            return None, f"must be at most {spec.max}"
        return value, None
    if not isinstance(value, (str, list)):
        return None, "wrong type"
    if spec.kind == "languages":
        if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            return None, "must be a list of language codes"
        langs = [x for x in LANGUAGES if x in value]  # canonical order, de-duplicated
        if set(value) - set(LANGUAGES):
            return None, f"allowed: {', '.join(LANGUAGES)}"
        if not langs:
            return None, "choose at least one language"
        return langs, None
    if not isinstance(value, str):
        return None, "must be text"
    value = value.strip()
    if spec.kind == "choice":
        return (value, None) if value in spec.choices else (None, f"allowed: {', '.join(spec.choices)}")
    if spec.kind == "timezone":
        return (value, None) if _timezone_ok(value) else (None, "unknown timezone, e.g. Asia/Kolkata")
    if spec.kind == "url":
        if value == "":
            return value, None
        u = urlparse(value)
        if u.scheme not in ("http", "https") or not u.netloc:
            return None, "must be an http:// or https:// address"
        return value, None
    if spec.max is not None and len(value) > spec.max:
        return None, f"must be at most {spec.max} characters"
    return value, None


def validate(changes: dict[str, Any]) -> tuple[dict[str, Any], list[dict]]:
    """Validate a batch of changes. `None` means 'reset to the server default'.

    An empty string for a secret means 'keep the current value' and is dropped.
    Returns (clean changes, errors as [{field, issue}]).
    """
    clean: dict[str, Any] = {}
    errors: list[dict] = []
    for key, value in changes.items():
        spec = SPECS.get(key)
        if spec is None:
            errors.append({"field": key, "issue": "not an editable setting"})
            continue
        if value is None:
            clean[key] = None
            continue
        if spec.secret and value == "":
            continue
        v, problem = check(key, value)
        if problem:
            errors.append({"field": key, "issue": problem})
        else:
            clean[key] = v
    return clean, errors


def cross_check(effective: dict[str, Any]) -> list[dict]:
    """Rules that span settings, checked on the values that would be in force."""
    errors = []
    if effective["upload_chunk_bytes"] > effective["recording_max_upload_bytes"]:
        errors.append({"field": "upload_chunk_bytes", "issue": "must not exceed the maximum recording size"})
    if effective["stt_provider"] == "whisper" and not effective["stt_whisper_url"]:
        errors.append({"field": "stt_whisper_url", "issue": "required for the whisper provider"})
    if effective["stt_provider"] in ("sarvam", "google") and not effective["stt_api_key"]:
        errors.append({"field": "stt_api_key", "issue": "required for this provider"})
    return errors


def merge(base: dict[str, Any], overrides: dict[str, Any]) -> dict[str, Any]:
    """Overrides stored in the database win over .env values. Unknown or invalid ones are ignored."""
    out = dict(base)
    for key, value in overrides.items():
        if key in SPECS:
            v, problem = check(key, value)
            if problem is None:
                out[key] = v
    return out


def describe(effective: dict[str, Any], overrides: dict[str, Any], base: dict[str, Any]) -> list[dict]:
    """What the settings screen shows: every editable setting with its value and source."""
    items = []
    for key, spec in SPECS.items():
        item = {
            "key": key, "group": spec.group, "label": spec.label, "help": spec.help,
            "kind": spec.kind, "min": spec.min, "max": spec.max, "unit": spec.unit,
            "choices": list(spec.choices), "secret": spec.secret,
            "overridden": key in overrides,
        }
        if spec.secret:
            item["value"] = None
            item["has_value"] = bool(effective.get(key))
            item["default"] = None
        else:
            item["value"] = effective.get(key)
            item["has_value"] = effective.get(key) not in (None, "", [])
            item["default"] = base.get(key)
        items.append(item)
    return items
