"""Workflow: Superroot changes runtime settings; they take effect without a restart."""

from tests.conftest import auth


def _items(body):
    return {i["key"]: i for i in body["items"]}


def test_only_superroot_reads_and_changes_settings(client, make_user):
    for role in ("admin", "assistant_admin", "surveyor"):
        _, tok = make_user(role)
        assert client.get("/v1/settings", headers=auth(tok)).status_code == 403
        assert client.patch("/v1/settings", headers=auth(tok),
                            json={"changes": {"timezone": "UTC"}}).status_code == 403


def test_change_applies_to_config_and_resets(client, make_user):
    _, root = make_user("superroot")
    _, sv = make_user("surveyor")
    r = client.patch("/v1/settings", headers=auth(root), json={"changes": {
        "location_interval_seconds": 120, "languages": ["en", "te"]}})
    assert r.status_code == 200, r.text
    assert _items(r.json())["location_interval_seconds"]["overridden"] is True
    cfg = client.get("/v1/config", headers=auth(sv)).json()
    assert cfg["location_interval_seconds"] == 120 and cfg["languages"] == ["te", "en"]

    r = client.patch("/v1/settings", headers=auth(root), json={"changes": {"location_interval_seconds": None}})
    item = _items(r.json())["location_interval_seconds"]
    assert item["overridden"] is False and item["value"] == item["default"]
    assert client.get("/v1/config", headers=auth(sv)).json()["location_interval_seconds"] == item["default"]


def test_invalid_changes_rejected_with_details(client, make_user):
    _, root = make_user("superroot")
    r = client.patch("/v1/settings", headers=auth(root), json={"changes": {
        "auto_checkout_hour_local": 30, "database_url": "postgresql://evil"}})
    assert r.status_code == 422
    fields = {d["field"] for d in r.json()["error"]["details"]}
    assert fields == {"auto_checkout_hour_local", "database_url"}
    r = client.patch("/v1/settings", headers=auth(root), json={"changes": {"stt_provider": "sarvam"}})
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "stt_api_key"


def test_secret_is_write_only_and_audited_by_name(client, make_user):
    _, root = make_user("superroot")
    r = client.patch("/v1/settings", headers=auth(root), json={"changes": {
        "stt_provider": "sarvam", "stt_api_key": "sk-very-secret"}})
    assert r.status_code == 200, r.text
    assert "sk-very-secret" not in r.text
    assert _items(r.json())["stt_api_key"]["has_value"] is True
    # Empty secret keeps the stored key.
    r = client.patch("/v1/settings", headers=auth(root), json={"changes": {"stt_api_key": "", "stt_model": "saarika:v2.5"}})
    assert r.status_code == 200 and _items(r.json())["stt_api_key"]["has_value"] is True
    audit = client.get("/v1/audit?action=settings.update", headers=auth(root))
    assert audit.status_code == 200 and "sk-very-secret" not in audit.text


def test_security_setting_applies_to_login(client, make_user):
    _, root = make_user("superroot")
    client.patch("/v1/settings", headers=auth(root), json={"changes": {"password_min_length": 12}})
    r = client.post("/v1/users", headers=auth(root), json={
        "username": "shortpw", "full_name": "S", "role": "surveyor", "password": "abc12345"})
    assert r.status_code == 422 and "12" in r.json()["error"]["details"][0]["issue"]
