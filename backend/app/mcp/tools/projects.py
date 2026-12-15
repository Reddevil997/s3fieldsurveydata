"""Projects, assignments, stats and documents."""

import uuid
from typing import Annotated, Literal

from mcp.server.mcpserver import MCPServer
from pydantic import Field

from app.mcp.context import run_as_caller
from app.modules.projects.service import ProjectService

READ_ONLY = {"readOnlyHint": True, "openWorldHint": False}
Cursor = Annotated[str | None, Field(description="next_cursor from the previous page")]
Limit = Annotated[int, Field(ge=1, le=200)]


def register(server: MCPServer) -> None:
    @server.tool(annotations=READ_ONLY)
    def list_projects(status: Literal["draft", "active", "closed"] | None = None, q: str | None = None,
                      cursor: Cursor = None, limit: Limit = 50) -> dict:
        """List research projects, newest first. Returns {items, next_cursor}."""
        return run_as_caller(lambda s, cfg, a: ProjectService(s, cfg).list_projects(a, status, q, cursor, limit))

    @server.tool(annotations=READ_ONLY)
    def get_project(project_id: uuid.UUID) -> dict:
        """A project's brief, target audience, goals, target count and respondent fields."""
        return run_as_caller(lambda s, cfg, a: ProjectService(s, cfg).get_project(a, project_id))

    @server.tool(annotations=READ_ONLY)
    def get_project_stats(project_id: uuid.UUID) -> dict:
        """Survey counts for a project: total, today, target and per surveyor."""
        return run_as_caller(lambda s, cfg, a: ProjectService(s, cfg).stats(a, project_id))

    @server.tool(annotations=READ_ONLY)
    def list_project_assignments(project_id: uuid.UUID, cursor: Cursor = None, limit: Limit = 50) -> dict:
        """Surveyors assigned to a project, with their date ranges."""
        return run_as_caller(lambda s, cfg, a: ProjectService(s, cfg).list_assignments(a, project_id, cursor, limit))

    @server.tool(annotations=READ_ONLY)
    def list_documents(project_id: uuid.UUID,
                       tag: Annotated[str | None, Field(description="Only documents with this tag")] = None,
                       cursor: Cursor = None, limit: Limit = 50) -> dict:
        """Tagged reference documents of a project. Read one with read_document_text(file.id)."""
        return run_as_caller(lambda s, cfg, a: ProjectService(s, cfg).list_documents(a, project_id, tag, cursor, limit))
