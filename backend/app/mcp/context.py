"""Glue between an MCP tool call and the application services (controller layer).

Each tool call gets its own database session and an Actor(via="mcp") rebuilt from the bearer
token, so a revoked token or deactivated account stops working on the very next call.
"""

from collections.abc import Callable
from typing import Any

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver.exceptions import ToolError
from pydantic_core import to_jsonable_python
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import session_factory
from app.core.errors import AppError
from app.mcp.config import get_mcp_settings
from app.mcp.oauth.service import OAuthService
from app.modules.identity.domain import Actor
from app.modules.settings.service import effective_settings

ServiceCall = Callable[[Session, Settings, Actor], Any]


def run_as_caller(fn: ServiceCall) -> Any:
    """Run one use case as the connected user and return JSON-safe data."""
    token = get_access_token()
    if token is None:
        raise ToolError("Not signed in. Reconnect the Field Survey connector in Claude.")
    session = session_factory()()
    try:
        try:
            settings = effective_settings(session, get_settings())
            actor = OAuthService(session, settings, get_mcp_settings()).actor_for_access_token(token.token)
            result = fn(session, settings, actor)
        except AppError as exc:
            detail = "; ".join(f"{d.get('field') or ''}: {d.get('issue')}".strip(": ") for d in exc.details)
            raise ToolError(f"{exc.code}: {exc.message}" + (f" ({detail})" if detail else "")) from exc
        return to_jsonable_python(result)
    finally:
        session.close()
