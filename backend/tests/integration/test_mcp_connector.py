"""Workflow: an admin connects Claude through OAuth and uses tools; others cannot."""

import pytest
from fastapi.testclient import TestClient

from tests.integration.mcp_helpers import (
    BASE,
    REDIRECT,
    VERIFIER,
    authorize_params,
    call_tool,
    code_from,
    data_of,
    hidden,
    login,
    register,
    rpc,
    text_of,
    tokens_for,
)


@pytest.fixture
def mcp_client(db):
    from app.main import create_app

    with TestClient(create_app(), base_url=BASE) as c:
        yield c


def test_discovery_metadata(mcp_client):
    r = mcp_client.get("/.well-known/oauth-protected-resource/mcp")
    assert r.json()["resource"] == f"{BASE}/mcp"
    assert r.json()["authorization_servers"] == [BASE]
    m = mcp_client.get("/.well-known/oauth-authorization-server").json()
    assert m["issuer"] == BASE
    assert m["code_challenge_methods_supported"] == ["S256"]
    assert m["registration_endpoint"].endswith("/oauth/register")


def test_mcp_requires_bearer_token_with_discovery_hint(mcp_client):
    r = rpc(mcp_client, None, "tools/list")
    assert r.status_code == 401
    assert "oauth-protected-resource" in r.headers["www-authenticate"]


def test_web_session_token_is_not_accepted_at_mcp(mcp_client, make_user):
    _, web_token = make_user("admin")
    assert rpc(mcp_client, web_token, "tools/list").status_code == 401


def test_admin_full_flow(mcp_client, make_user):
    make_user("assistant_admin", username="asst1")
    reg = register(mcp_client)
    page = mcp_client.get("/oauth/authorize", params=authorize_params(reg["client_id"]))
    assert page.status_code == 200
    assert "Claude" in page.text and "claude.ai" in page.text
    assert page.headers["x-frame-options"] == "DENY"
    assert hidden(page.text, "code_challenge") == authorize_params(reg["client_id"])["code_challenge"]

    tok = tokens_for(mcp_client, "asst1", reg)
    assert tok["token_type"] == "Bearer" and tok["refresh_token"]

    init = rpc(mcp_client, tok["access_token"], "initialize", {
        "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}})
    assert init.status_code == 200, init.text
    assert "Field Survey" in init.json()["result"]["instructions"]

    tools = rpc(mcp_client, tok["access_token"], "tools/list").json()["result"]["tools"]
    assert {"whoami", "list_users", "get_user"} <= {t["name"] for t in tools}

    me = call_tool(mcp_client, tok["access_token"], "whoami")
    assert not me.get("isError")
    assert data_of(me)["user"]["username"] == "asst1"
    users = call_tool(mcp_client, tok["access_token"], "list_users", {"role": "assistant_admin"})
    assert [u["username"] for u in data_of(users)["items"]] == ["asst1"]

    # refresh rotates: new pair works, old refresh token is dead
    r = mcp_client.post("/oauth/token", data={"grant_type": "refresh_token", "client_id": reg["client_id"],
                                              "refresh_token": tok["refresh_token"]})
    assert r.status_code == 200, r.text
    new = r.json()
    assert data_of(call_tool(mcp_client, new["access_token"], "whoami"))["user"]["username"] == "asst1"
    again = mcp_client.post("/oauth/token", data={"grant_type": "refresh_token", "client_id": reg["client_id"],
                                                  "refresh_token": tok["refresh_token"]})
    assert again.status_code == 400 and again.json()["error"] == "invalid_grant"

    # revocation
    assert mcp_client.post("/oauth/revoke", data={"token": new["access_token"],
                                                  "client_id": reg["client_id"]}).status_code == 200
    assert rpc(mcp_client, new["access_token"], "tools/list").status_code == 401


def test_actions_are_audited_as_mcp(mcp_client, make_user, db):
    from sqlalchemy import text

    make_user("admin", username="adm1")
    tok = tokens_for(mcp_client, "adm1")
    call_tool(mcp_client, tok["access_token"], "whoami")
    rows = db.execute(text("select action, via from audit_log where action like 'connector.%'")).all()
    assert ("connector.authorize", "mcp") in [tuple(r) for r in rows]


def test_surveyor_cannot_connect(mcp_client, make_user):
    make_user("surveyor", username="intern1")
    reg = register(mcp_client)
    r = login(mcp_client, reg["client_id"], "intern1")
    assert r.status_code == 401
    assert "Only Superroot, Admin and Assistant Admin" in r.text


def test_wrong_password_shows_form_again(mcp_client, make_user):
    make_user("admin", username="adm2")
    reg = register(mcp_client)
    r = login(mcp_client, reg["client_id"], "adm2", "wrong-pass1")
    assert r.status_code == 401
    assert "Invalid username or password" in r.text
    assert "value='adm2'" in r.text


def test_code_is_single_use_and_needs_pkce(mcp_client, make_user):
    make_user("admin", username="adm3")
    reg = register(mcp_client)
    code = code_from(login(mcp_client, reg["client_id"], "adm3"))
    base = {"grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT,
            "client_id": reg["client_id"]}
    bad = mcp_client.post("/oauth/token", data={**base, "code_verifier": "w" * 50})
    assert bad.status_code == 400 and bad.json()["error"] == "invalid_grant"
    ok = mcp_client.post("/oauth/token", data={**base, "code_verifier": VERIFIER})
    assert ok.status_code == 200
    replay = mcp_client.post("/oauth/token", data={**base, "code_verifier": VERIFIER})
    assert replay.status_code == 400
    # the replay revoked the refresh token issued from that code
    r = mcp_client.post("/oauth/token", data={"grant_type": "refresh_token", "client_id": reg["client_id"],
                                              "refresh_token": ok.json()["refresh_token"]})
    assert r.status_code == 400


def test_unknown_client_and_unregistered_redirect_are_not_redirected(mcp_client):
    r = mcp_client.get("/oauth/authorize", params=authorize_params("nope"), follow_redirects=False)
    assert r.status_code == 400 and "Cannot connect" in r.text
    reg = register(mcp_client)
    r = mcp_client.get("/oauth/authorize", params=authorize_params(reg["client_id"], redirect_uri="https://evil.example/cb"),
                       follow_redirects=False)
    assert r.status_code == 400


def test_bad_pkce_method_redirects_with_error(mcp_client):
    reg = register(mcp_client)
    r = mcp_client.get("/oauth/authorize", params=authorize_params(reg["client_id"], code_challenge_method="plain"),
                       follow_redirects=False)
    assert r.status_code == 302
    assert r.headers["location"].startswith(REDIRECT) and "error=invalid_request" in r.headers["location"]


def test_register_rejects_http_redirects(mcp_client):
    r = mcp_client.post("/oauth/register", json={"redirect_uris": ["http://evil.example/cb"]})
    assert r.status_code == 400 and r.json()["error"] == "invalid_redirect_uri"


def test_confidential_client_needs_secret(mcp_client, make_user):
    make_user("admin", username="adm4")
    reg = register(mcp_client, "client_secret_post")
    assert reg["client_secret"]
    code = code_from(login(mcp_client, reg["client_id"], "adm4"))
    base = {"grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT,
            "client_id": reg["client_id"], "code_verifier": VERIFIER}
    assert mcp_client.post("/oauth/token", data=base).status_code == 401
    ok = mcp_client.post("/oauth/token", data={**base, "client_secret": reg["client_secret"]})
    assert ok.status_code == 200


def test_deactivated_admin_loses_access(mcp_client, make_user, db):
    from app.core.config import get_settings
    from app.modules.identity.service import IdentityService

    boss, _ = make_user("superroot", username="root1")
    adm, _ = make_user("admin", username="adm5")
    reg = register(mcp_client)
    tok = tokens_for(mcp_client, "adm5", reg)
    from app.modules.identity.domain import Actor, Role

    IdentityService(db, get_settings()).set_status(Actor(boss.id, Role.SUPERROOT), adm.id, False)
    assert rpc(mcp_client, tok["access_token"], "tools/list").status_code == 401
    r = mcp_client.post("/oauth/token", data={"grant_type": "refresh_token", "client_id": reg["client_id"],
                                              "refresh_token": tok["refresh_token"]})
    assert r.status_code == 400 and r.json()["error"] == "invalid_grant"


def test_tool_errors_are_reported_not_crashes(mcp_client, make_user):
    import uuid

    make_user("admin", username="adm6")
    tok = tokens_for(mcp_client, "adm6")
    res = call_tool(mcp_client, tok["access_token"], "get_user", {"user_id": str(uuid.uuid4())})
    assert res["isError"] and "not_found" in text_of(res)
