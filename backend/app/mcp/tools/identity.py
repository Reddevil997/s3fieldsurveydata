"""Who am I, and the team's accounts."""

import uuid
from typing import Annotated, Literal

from mcp.server.mcpserver import MCPServer
from pydantic import Field

from app.mcp.context import run_as_caller
from app.modules.identity.service import IdentityService

READ_ONLY = {"readOnlyHint": True, "openWorldHint": False}


def register(server: MCPServer) -> None:
    @server.tool(annotations=READ_ONLY)
    def whoami() -> dict:
        """The Field Survey account Claude is connected as, with its role and allowed actions."""
        return run_as_caller(lambda s, cfg, actor: IdentityService(s, cfg).me(actor))

    @server.tool(annotations=READ_ONLY)
    def list_users(
        role: Literal["superroot", "admin", "assistant_admin", "surveyor"] | None = None,
        status: Literal["active", "deactivated"] | None = None,
        q: Annotated[str | None, Field(description="Search in username and full name")] = None,
        cursor: Annotated[str | None, Field(description="next_cursor from the previous page")] = None,
        limit: Annotated[int, Field(ge=1, le=200)] = 50,
    ) -> dict:
        """List team accounts (surveyors and admins), newest first. Returns {items, next_cursor}."""
        return run_as_caller(
            lambda s, cfg, actor: IdentityService(s, cfg).list_users(actor, role, status, q, cursor, limit))

    @server.tool(annotations=READ_ONLY)
    def get_user(user_id: uuid.UUID) -> dict:
        """One account by id."""
        return run_as_caller(lambda s, cfg, actor: IdentityService(s, cfg).get_user(actor, user_id))
