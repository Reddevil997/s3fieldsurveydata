"""Where surveyors are and the ground they covered."""

import uuid
from datetime import date
from typing import Annotated

from mcp.server.mcpserver import MCPServer
from pydantic import Field

from app.mcp.context import run_as_caller
from app.mcp.coverage.domain import summarize
from app.modules.locations.service import LocationService

READ_ONLY = {"readOnlyHint": True, "openWorldHint": False}
Day = Annotated[date | None, Field(description="Local day YYYY-MM-DD (Asia/Kolkata)")]


def register(server: MCPServer) -> None:
    @server.tool(annotations=READ_ONLY)
    def get_live_positions() -> dict:
        """Latest known position of every surveyor, whether they are online now and checked in today.
        Returns {items}."""
        return run_as_caller(lambda s, cfg, a: {"items": LocationService(s, cfg).live(a)})

    @server.tool(annotations=READ_ONLY)
    def get_location_coverage_summary(project_id: uuid.UUID | None = None, surveyor_id: uuid.UUID | None = None,
                                      date_from: Day = None, date_to: Day = None) -> dict:
        """Per surveyor and day: trail points, approximate distance walked (km), surveys taken, flagged surveys
        and bounding box [min_lng, min_lat, max_lng, max_lat]. Defaults to recent days."""
        return run_as_caller(lambda s, cfg, a: summarize(
            LocationService(s, cfg).coverage(a, project_id, surveyor_id, date_from, date_to), cfg.timezone))

    @server.tool(annotations=READ_ONLY)
    def get_location_history(surveyor_id: uuid.UUID, day: date) -> dict:
        """One surveyor's day: work day check-in/out, trail points and survey pins."""
        return run_as_caller(lambda s, cfg, a: LocationService(s, cfg).history(a, surveyor_id, day))
