"""Remote MCP server (streamable HTTP at /mcp) for admins' Claude apps.

The server is a resource server: it accepts only access tokens issued by this app's own OAuth
endpoints (app/api/v1/oauth.py) and answers 401 with a WWW-Authenticate header pointing to
/.well-known/oauth-protected-resource so Claude can discover how to sign in.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import anyio.to_thread
from fastapi import FastAPI
from mcp.server.auth.middleware.auth_context import AuthContextMiddleware
from mcp.server.auth.middleware.bearer_auth import BearerAuthBackend
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.middleware.authentication import AuthenticationMiddleware
from starlette.routing import Route

from app.core.config import Settings, get_settings
from app.core.db import session_factory
from app.core.errors import AppError
from app.mcp.config import get_mcp_settings
from app.mcp.oauth.domain import SCOPE
from app.mcp.oauth.service import OAuthService
from app.mcp.tools import register_all

INSTRUCTIONS = """\
Field Survey is the team's research app: surveyors (interns) interview respondents in Hyderabad
in Telugu, Hindi or English, and admins design questionnaires and review results.
You act as the signed-in admin, with exactly their permissions. Anything you create is a draft
or reviewable record: questionnaire drafts still need approval in the app, and impressions are
marked as written by Claude until an admin reviews them. Lists are paginated: pass next_cursor
back as cursor to get more."""


class SessionTokenVerifier:
    """Validates connector access tokens against user_sessions (client="mcp")."""

    def __init__(self, settings: Settings):
        self.settings = settings

    async def verify_token(self, token: str) -> AccessToken | None:
        return await anyio.to_thread.run_sync(self._verify, token)

    def _verify(self, token: str) -> AccessToken | None:
        session = session_factory()()
        try:
            svc = OAuthService(session, self.settings, get_mcp_settings())
            try:
                actor = svc.actor_for_access_token(token)
            except AppError:
                return None
            expires = svc.access_token_expiry(token)
            return AccessToken(
                token=token, client_id="mcp", scopes=[SCOPE], subject=str(actor.user_id),
                expires_at=int(expires.timestamp()) if expires else None, resource=svc.resource_url,
            )
        finally:
            session.close()


def build_server(settings: Settings) -> MCPServer:
    base = settings.public_base_url.rstrip("/")
    server = MCPServer(
        name="fieldsurvey",
        title="Field Survey",
        instructions=INSTRUCTIONS,
        version="1.0.0",
        token_verifier=SessionTokenVerifier(settings),
        auth=AuthSettings(issuer_url=base, resource_server_url=f"{base}/mcp", required_scopes=[SCOPE],
                          validate_token_resource=True),
    )
    register_all(server)
    return server


def mount_mcp(app: FastAPI) -> None:
    """Serve the OAuth endpoints and the MCP endpoint from the main app (called once in create_app)."""
    from app.api.v1 import oauth  # local import: oauth router is only needed when mounting

    settings = get_settings()
    server = build_server(settings)
    sub = server.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        # Bearer tokens protect the endpoint; the public host name is the owner's own domain.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    endpoint = next(r.endpoint for r in sub.routes if isinstance(r, Route) and r.path == "/mcp")
    verifier = SessionTokenVerifier(settings)
    backend = BearerAuthBackend(verifier, resource_server_url=server.settings.auth.resource_server_url)
    asgi = AuthenticationMiddleware(AuthContextMiddleware(endpoint), backend=backend)

    app.include_router(oauth.router)
    app.router.routes.append(Route("/mcp", endpoint=asgi))

    previous = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(a: FastAPI) -> AsyncIterator:
        async with previous(a) as state, server.session_manager.run():
            yield state

    app.router.lifespan_context = lifespan
