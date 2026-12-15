"""Collected surveys (with answers and transcripts) and the admin dashboard."""

import uuid
from datetime import date
from typing import Annotated

from mcp.server.mcpserver import MCPServer
from pydantic import Field

from app.mcp.context import run_as_caller
from app.modules.surveys.service import SurveyService

READ_ONLY = {"readOnlyHint": True, "openWorldHint": False}


def register(server: MCPServer) -> None:
    @server.tool(annotations=READ_ONLY)
    def list_surveys(
        project_id: uuid.UUID | None = None,
        surveyor_id: uuid.UUID | None = None,
        date_from: Annotated[date | None, Field(description="First local day (YYYY-MM-DD), Asia/Kolkata")] = None,
        date_to: Annotated[date | None, Field(description="Last local day (YYYY-MM-DD), inclusive")] = None,
        cursor: Annotated[str | None, Field(description="next_cursor from the previous page")] = None,
        limit: Annotated[int, Field(ge=1, le=200)] = 50,
    ) -> dict:
        """Submitted surveys, newest first: respondent code, surveyor, time, language, location and flags
        (far_from_trail, mock_location, no_location). Use get_survey for answers."""
        return run_as_caller(lambda s, cfg, a: SurveyService(s, cfg).list(
            a, project_id, surveyor_id, date_from, date_to, cursor, limit))

    @server.tool(annotations=READ_ONLY)
    def get_survey(survey_id: uuid.UUID) -> dict:
        """One survey with all answers (by question key), respondent profile, recordings and their transcripts.
        Pair with get_questionnaire_version(questionnaire_version_id) to see the question texts."""
        return run_as_caller(lambda s, cfg, a: SurveyService(s, cfg).get(a, survey_id))

    @server.tool(annotations=READ_ONLY)
    def get_dashboard() -> dict:
        """Today at a glance: surveys today and total, flagged today, active projects, surveyors checked in,
        recent sync rejections, and per-project progress against targets."""
        return run_as_caller(lambda s, cfg, a: SurveyService(s, cfg).dashboard(a))
