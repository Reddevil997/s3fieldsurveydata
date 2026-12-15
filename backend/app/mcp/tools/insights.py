"""Field Insights, recording transcripts and Claude's respondent impressions."""

import uuid
from typing import Annotated, Any, Literal

from mcp.server.mcpserver import MCPServer
from pydantic import Field

from app.mcp.context import run_as_caller
from app.modules.impressions.service import ImpressionsService
from app.modules.insights.service import InsightsService
from app.modules.recordings.service import RecordingsService

READ_ONLY = {"readOnlyHint": True, "openWorldHint": False}
REVIEWABLE_WRITE = {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False,
                    "openWorldHint": False}


def register(server: MCPServer) -> None:
    @server.tool(annotations=READ_ONLY)
    def get_field_insights(survey_id: uuid.UUID) -> dict:
        """The surveyor's Field Insights for a survey: notes, voice notes (with transcripts), chat entries and
        replies (threaded by parent_id), with attachments. Returns {items}."""
        return run_as_caller(lambda s, cfg, a: {"items": InsightsService(s, cfg).list_entries(a, survey_id)})

    @server.tool(annotations=READ_ONLY)
    def list_recordings(survey_id: uuid.UUID) -> dict:
        """Interview recordings of a survey with transcript status and text. Returns {items}."""
        return run_as_caller(lambda s, cfg, a: {"items": RecordingsService(s, cfg).list_recordings(a, survey_id)})

    @server.tool(annotations=READ_ONLY)
    def get_transcript(transcript_id: uuid.UUID) -> dict:
        """A full transcript with timed segments and language."""
        return run_as_caller(lambda s, cfg, a: RecordingsService(s, cfg).get_transcript(a, transcript_id))

    @server.tool(annotations=READ_ONLY)
    def list_impressions(project_id: uuid.UUID | None = None, survey_id: uuid.UUID | None = None,
                         reviewed: bool | None = None,
                         cursor: Annotated[str | None, Field(description="next_cursor")] = None,
                         limit: Annotated[int, Field(ge=1, le=200)] = 50) -> dict:
        """Saved respondent/project impressions, with who wrote them (via mcp = Claude) and review state."""
        return run_as_caller(lambda s, cfg, a: ImpressionsService(s, cfg).list(
            a, project_id, survey_id, reviewed, cursor, limit))

    @server.tool(annotations=REVIEWABLE_WRITE)
    def save_impression(
        project_id: uuid.UUID,
        scope: Literal["survey", "project"],
        summary: Annotated[str, Field(min_length=1, description="Plain-language impression for the team")],
        survey_id: Annotated[uuid.UUID | None, Field(description="Required when scope is survey")] = None,
        structured: Annotated[dict[str, Any] | None, Field(description=(
            "Optional fields, e.g. {interest, needs, objections, willingness_to_pay, quotes, sentiment}"))] = None,
    ) -> dict:
        """Save Claude's impression of one respondent (scope survey) or of a whole project. It is marked as
        written via Claude and stays unreviewed until an admin reviews it in the app."""
        data = {"project_id": project_id, "survey_id": survey_id, "scope": scope, "summary": summary,
                "structured": structured}
        return run_as_caller(lambda s, cfg, a: ImpressionsService(s, cfg).create(a, data))
