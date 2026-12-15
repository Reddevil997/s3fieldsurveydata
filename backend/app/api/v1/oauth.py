"""OAuth 2.1 authorization server for the Claude connector (transport only).

Served at the site root (not under /v1) because OAuth discovery requires these paths.
Errors on these endpoints follow RFC 6749 (`{"error", "error_description"}`), not the app's error
structure, because OAuth clients expect that shape.
"""

import base64
from typing import Annotated
from urllib.parse import unquote, urlsplit

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from app.core.deps import SessionDep, SettingsDep
from app.mcp.config import MCPSettings, get_mcp_settings
from app.mcp.oauth import pages
from app.mcp.oauth.domain import OAuthProblem, add_query
from app.mcp.oauth.service import LoginFailed, OAuthService

router = APIRouter(tags=["connector-oauth"])

MCPSettingsDep = Annotated[MCPSettings, Depends(get_mcp_settings)]
_NO_STORE = {"Cache-Control": "no-store", "Pragma": "no-cache"}
_PAGE_HEADERS = {"X-Frame-Options": "DENY", "Content-Security-Policy": "frame-ancestors 'none'",
                 "Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}


def _svc(session: SessionDep, settings: SettingsDep, mcp_settings: MCPSettingsDep) -> OAuthService:
    return OAuthService(session, settings, mcp_settings)


ServiceDep = Annotated[OAuthService, Depends(_svc)]


def _oauth_error(p: OAuthProblem) -> JSONResponse:
    status = 401 if p.error == "invalid_client" else 400
    return JSONResponse({"error": p.error, "error_description": p.description}, status_code=status,
                        headers=_NO_STORE)


def _basic_auth(request: Request) -> tuple[str, str] | None:
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("basic "):
        return None
    try:
        user, _, pw = base64.b64decode(header[6:]).decode().partition(":")
    except Exception:  # noqa: BLE001
        return None
    return unquote(user), unquote(pw)


@router.get("/.well-known/oauth-authorization-server")
@router.get("/.well-known/oauth-authorization-server/{_path:path}")
@router.get("/.well-known/openid-configuration")
def authorization_server_metadata(svc: ServiceDep, _path: str = ""):
    return svc.authorization_server_metadata()


@router.get("/.well-known/oauth-protected-resource")
@router.get("/.well-known/oauth-protected-resource/{_path:path}")
def protected_resource_metadata(svc: ServiceDep, _path: str = ""):
    return svc.protected_resource_metadata()


@router.post("/oauth/register", status_code=201)
async def register(request: Request, svc: ServiceDep):
    try:
        data = await request.json()
        if not isinstance(data, dict):
            raise ValueError
    except ValueError:
        return _oauth_error(OAuthProblem("invalid_client_metadata", "body must be a JSON object"))
    try:
        return JSONResponse(svc.register_client(data), status_code=201, headers=_NO_STORE)
    except OAuthProblem as p:
        return _oauth_error(p)


def _client_page(svc: OAuthService, params: dict, error: str | None = None, username: str = "") -> Response:
    """Render the sign-in form, or redirect protocol errors back to a verified redirect_uri."""
    try:
        client, redirect_uri = svc.check_client_and_redirect(params.get("client_id"), params.get("redirect_uri"))
    except OAuthProblem as p:
        return HTMLResponse(pages.error_page(p.description), status_code=400, headers=_PAGE_HEADERS)
    try:
        svc.check_authorization_request(params)
    except OAuthProblem as p:
        return RedirectResponse(add_query(redirect_uri, {"error": p.error, "error_description": p.description,
                                                         "state": params.get("state"), "iss": svc.issuer}),
                                status_code=302)
    params = {**params, "redirect_uri": redirect_uri}
    html = pages.login_form(params, client.client_name, urlsplit(redirect_uri).hostname or "", error, username)
    return HTMLResponse(html, status_code=200 if not error else 401, headers=_PAGE_HEADERS)


@router.get("/oauth/authorize", response_class=HTMLResponse)
def authorize_page(request: Request, svc: ServiceDep):
    params = {f: request.query_params.get(f) for f in pages.AUTHORIZE_FIELDS}
    return _client_page(svc, params)


@router.post("/oauth/authorize", response_class=HTMLResponse)
async def authorize_submit(request: Request, svc: ServiceDep):
    form = await request.form()
    params = {f: (str(form.get(f)) if form.get(f) else None) for f in pages.AUTHORIZE_FIELDS}
    username, password = str(form.get("username") or ""), str(form.get("password") or "")
    try:
        url = svc.authorize(params, username, password)
    except LoginFailed as exc:
        return _client_page(svc, params, str(exc), username)
    except OAuthProblem:
        return _client_page(svc, params)
    return RedirectResponse(url, status_code=302)


@router.post("/oauth/token")
async def token(request: Request, svc: ServiceDep):
    form = {k: str(v) for k, v in (await request.form()).items()}
    try:
        return JSONResponse(svc.token(form, _basic_auth(request)), headers=_NO_STORE)
    except OAuthProblem as p:
        return _oauth_error(p)


@router.post("/oauth/revoke")
async def revoke(request: Request, svc: ServiceDep):
    form = {k: str(v) for k, v in (await request.form()).items()}
    try:
        svc.revoke(form, _basic_auth(request))
    except OAuthProblem as p:
        return _oauth_error(p)
    return Response(status_code=200, headers=_NO_STORE)
