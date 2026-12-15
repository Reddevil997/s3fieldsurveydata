"""Respondent/project impression rules. Pure Python.

Impressions are written by admins, usually through the Claude connector (via="mcp"), and are
reviewable: an admin marks each one reviewed.
"""

import json

SCOPES = frozenset({"survey", "project"})
MAX_SUMMARY = 20000
MAX_STRUCTURED_BYTES = 64 * 1024


def impression_problems(scope: str, survey_id, summary: str, structured: dict | None) -> list[dict]:
    problems = []
    if scope not in SCOPES:
        problems.append({"field": "scope", "issue": "must be survey or project"})
    if scope == "survey" and survey_id is None:
        problems.append({"field": "survey_id", "issue": "required for survey impressions"})
    if scope == "project" and survey_id is not None:
        problems.append({"field": "survey_id", "issue": "must be empty for project impressions"})
    s = (summary or "").strip()
    if not s:
        problems.append({"field": "summary", "issue": "required"})
    elif len(s) > MAX_SUMMARY:
        problems.append({"field": "summary", "issue": f"at most {MAX_SUMMARY} characters"})
    if structured is not None:
        if not isinstance(structured, dict):
            problems.append({"field": "structured", "issue": "must be an object"})
        elif len(json.dumps(structured, default=str)) > MAX_STRUCTURED_BYTES:
            problems.append({"field": "structured", "issue": "too large"})
    return problems


def may_manage(*, is_admin: bool) -> bool:
    """Only admin roles read, create and review impressions; surveyors never see them."""
    return is_admin
