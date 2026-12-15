"""Helpers for driving the connector's OAuth flow and MCP endpoint in tests."""

import re
from urllib.parse import parse_qs, urlsplit

from app.mcp.oauth.domain import s256

REDIRECT = "https://claude.ai/api/mcp/auth_callback"
VERIFIER = "v" * 50
BASE = "http://localhost:8000"
MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json",
               "MCP-Protocol-Version": "2025-06-18"}


def register(client, auth_method: str = "none") -> dict:
    r = client.post("/oauth/register", json={"client_name": "Claude", "redirect_uris": [REDIRECT],
                                             "token_endpoint_auth_method": auth_method})
    assert r.status_code == 201, r.text
    return r.json()


def authorize_params(client_id: str, **extra) -> dict:
    return {"response_type": "code", "client_id": client_id, "redirect_uri": REDIRECT,
            "code_challenge": s256(VERIFIER), "code_challenge_method": "S256", "state": "st8",
            "scope": "fieldsurvey", "resource": f"{BASE}/mcp", **extra}


def login(client, client_id: str, username: str, password: str = "pass1234!"):
    return client.post("/oauth/authorize", data={**authorize_params(client_id), "username": username,
                                                 "password": password}, follow_redirects=False)


def code_from(resp) -> str:
    assert resp.status_code == 302, resp.text
    q = parse_qs(urlsplit(resp.headers["location"]).query)
    assert q["state"] == ["st8"]
    return q["code"][0]


def tokens_for(client, username: str, reg: dict | None = None) -> dict:
    reg = reg or register(client)
    code = code_from(login(client, reg["client_id"], username))
    r = client.post("/oauth/token", data={"grant_type": "authorization_code", "code": code,
                                          "redirect_uri": REDIRECT, "client_id": reg["client_id"],
                                          "code_verifier": VERIFIER, "resource": f"{BASE}/mcp"})
    assert r.status_code == 200, r.text
    return r.json()


_id = 0


def rpc(client, token: str | None, method: str, params: dict | None = None):
    global _id
    _id += 1
    headers = dict(MCP_HEADERS)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return client.post("/mcp", headers=headers,
                       json={"jsonrpc": "2.0", "id": _id, "method": method, "params": params or {}})


def call_tool(client, token: str, name: str, arguments: dict | None = None) -> dict:
    r = rpc(client, token, "tools/call", {"name": name, "arguments": arguments or {}})
    assert r.status_code == 200, r.text
    return r.json()["result"]


def text_of(result: dict) -> str:
    return " ".join(c.get("text", "") for c in result["content"])


def hidden(html: str, name: str) -> str:
    m = re.search(rf"name='{name}' value='([^']*)'", html)
    return m.group(1) if m else ""


def data_of(result: dict):
    import json

    assert not result.get("isError"), result
    if "structuredContent" in result:
        return result["structuredContent"]
    return json.loads(text_of(result))
