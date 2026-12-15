"""Questionnaires: read them, and write drafts that an admin approves in the app."""

import uuid
from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from pydantic import Field

from app.mcp.context import run_as_caller
from app.modules.questionnaires.service import QuestionnaireService

READ_ONLY = {"readOnlyHint": True, "openWorldHint": False}
DRAFT_WRITE = {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}
Definition = Annotated[dict[str, Any], Field(description=(
    "Questionnaire definition JSON (schema 1): {schema:1, languages:[en,te,hi], sections:[{key,title:{en,te,hi},"
    "questions:[{key,type,text:{en,te,hi},required,options?,show_if?}]}]}. Types: single_choice, multi_choice, "
    "rating, short_text, long_text, number. Call questionnaire_format for the full rules."))]

FORMAT_HELP = """Questionnaire definition format (schema 1)
- Top level: {"schema": 1, "languages": ["en","te","hi"], "sections": [...]}.
- Section: {"key", "title": {"en": ..., "te": ..., "hi": ...}, "questions": [...]}.
- Question: {"key", "type", "text": {lang: str}, "required": bool, ...}.
  type: single_choice | multi_choice | rating | short_text | long_text | number.
  single_choice/multi_choice need "options": [{"value": str, "label": {lang: str}}]; multi_choice may set
  "max_selected". rating has integer "min"/"max" (default 1..5); number may have "min"/"max".
- Branching: "show_if": {"question": key, "op": op, "value": v} with op equals, not_equals, in (list),
  includes (multi_choice), gt, lt. It may only refer to an earlier question. Hidden questions are not answered.
- Keys are unique across the definition and match ^[a-z][a-z0-9_]{0,63}$.
- Every text/label/title needs "en"; add "te" (Telugu) and "hi" (Hindi) for field use in Hyderabad.
Validate with validate_questionnaire before saving. Saved versions are drafts until an admin approves them
in the app."""


def register(server: MCPServer) -> None:
    @server.tool(annotations=READ_ONLY)
    def questionnaire_format() -> str:
        """The rules for questionnaire definitions (read before drafting one)."""
        return FORMAT_HELP

    @server.tool(annotations=READ_ONLY)
    def validate_questionnaire(definition: Definition) -> dict:
        """Check a definition without saving it. Returns {valid, errors:[{path, issue}]}."""
        return run_as_caller(lambda s, cfg, a: QuestionnaireService(s, cfg).validate(a, definition))

    @server.tool(annotations=READ_ONLY)
    def list_questionnaires(project_id: uuid.UUID,
                            cursor: Annotated[str | None, Field(description="next_cursor")] = None,
                            limit: Annotated[int, Field(ge=1, le=200)] = 50) -> dict:
        """Questionnaires of a project with their latest and approved version summaries."""
        return run_as_caller(
            lambda s, cfg, a: QuestionnaireService(s, cfg).list_for_project(a, project_id, cursor, limit))

    @server.tool(annotations=READ_ONLY)
    def get_questionnaire(questionnaire_id: uuid.UUID) -> dict:
        """A questionnaire with all its versions."""
        return run_as_caller(lambda s, cfg, a: QuestionnaireService(s, cfg).get(a, questionnaire_id))

    @server.tool(annotations=READ_ONLY)
    def get_questionnaire_version(version_id: uuid.UUID) -> dict:
        """One version with its full definition, status and approval details."""
        return run_as_caller(lambda s, cfg, a: QuestionnaireService(s, cfg).get_version(a, version_id))

    @server.tool(annotations=DRAFT_WRITE)
    def create_questionnaire_draft(project_id: uuid.UUID, title: Annotated[str, Field(min_length=1, max_length=200)],
                                   definition: Definition,
                                   notes: Annotated[str | None, Field(description="Rationale for reviewers")] = None
                                   ) -> dict:
        """Create a new questionnaire (version 1, status draft, source claude). An admin approves it in the app."""
        data = {"title": title, "definition": definition, "notes": notes}
        return run_as_caller(lambda s, cfg, a: QuestionnaireService(s, cfg).create(a, project_id, data))

    @server.tool(annotations=DRAFT_WRITE)
    def add_questionnaire_version_draft(questionnaire_id: uuid.UUID, definition: Definition,
                                        notes: str | None = None) -> dict:
        """Add a new draft version to an existing questionnaire (e.g. a revision of the approved one)."""
        data = {"definition": definition, "notes": notes}
        return run_as_caller(lambda s, cfg, a: QuestionnaireService(s, cfg).new_version(a, questionnaire_id, data))

    @server.tool(annotations=DRAFT_WRITE)
    def edit_questionnaire_draft(version_id: uuid.UUID, definition: Definition, notes: str | None = None) -> dict:
        """Replace the definition of a version that is still a draft."""
        data = {"definition": definition, "notes": notes}
        return run_as_caller(lambda s, cfg, a: QuestionnaireService(s, cfg).edit_version(a, version_id, data))
