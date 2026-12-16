"""Runtime settings rules (app/modules/settings/domain.py)."""

from app.core.config import Settings
from app.modules.settings import domain

BASE = Settings().model_dump()


def test_int_bounds_and_types():
    assert domain.check("location_interval_seconds", 120) == (120, None)
    assert domain.check("location_interval_seconds", 5)[1] == "must be at least 30"
    assert domain.check("auto_checkout_hour_local", 24)[1] == "must be at most 23"
    assert domain.check("session_ttl_hours", "12")[1] == "must be a whole number"
    assert domain.check("session_ttl_hours", True)[1] == "must be a whole number"


def test_languages_normalised_and_restricted():
    assert domain.check("languages", ["en", "te", "en"]) == (["te", "en"], None)
    assert domain.check("languages", [])[1] == "choose at least one language"
    assert domain.check("languages", ["fr"])[1].startswith("allowed")


def test_timezone_choice_and_url():
    assert domain.check("timezone", "Asia/Kolkata") == ("Asia/Kolkata", None)
    assert domain.check("timezone", "Mars/Base")[1] is not None
    assert domain.check("stt_provider", "sarvam") == ("sarvam", None)
    assert domain.check("stt_provider", "openai")[1].startswith("allowed")
    assert domain.check("stt_whisper_url", "ftp://x")[1] is not None
    assert domain.check("stt_whisper_url", "") == ("", None)


def test_infrastructure_settings_are_not_editable():
    for key in ("database_url", "public_base_url", "file_url_secret", "bootstrap_password",
                "storage_backend", "s3_secret_key"):
        _, errors = domain.validate({key: "x"})
        assert errors == [{"field": key, "issue": "not an editable setting"}]


def test_null_resets_and_empty_secret_keeps():
    clean, errors = domain.validate({"timezone": None, "stt_api_key": ""})
    assert errors == [] and clean == {"timezone": None}


def test_cross_rules():
    eff = domain.merge(BASE, {"stt_provider": "whisper"})
    assert {"field": "stt_whisper_url", "issue": "required for the whisper provider"} in domain.cross_check(eff)
    eff = domain.merge(BASE, {"stt_provider": "sarvam"})
    assert domain.cross_check(eff)[0]["field"] == "stt_api_key"
    eff = domain.merge(BASE, {"upload_chunk_bytes": 50 * domain.MB, "recording_max_upload_bytes": 10 * domain.MB})
    assert domain.cross_check(eff)[0]["field"] == "upload_chunk_bytes"


def test_merge_ignores_invalid_or_unknown_overrides():
    out = domain.merge(BASE, {"location_interval_seconds": 1, "database_url": "x", "timezone": "UTC"})
    assert out["location_interval_seconds"] == BASE["location_interval_seconds"]
    assert out["database_url"] == BASE["database_url"]
    assert out["timezone"] == "UTC"


def test_describe_never_returns_secrets():
    eff = domain.merge(BASE, {"stt_api_key": "sk-secret"})
    items = {i["key"]: i for i in domain.describe(eff, {"stt_api_key": "sk-secret"}, BASE)}
    assert items["stt_api_key"]["value"] is None and items["stt_api_key"]["has_value"] is True
    assert "sk-secret" not in repr(items)
