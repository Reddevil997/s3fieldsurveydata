"""Project, assignment and document rules.

Pure Python. No FastAPI or SQLAlchemy imports (enforced by tests/unit/test_layering.py).
"""

import enum
from datetime import date

MAX_RESPONDENT_FIELDS = 30
MAX_TAGS = 20
TAG_MAX_LEN = 50
FIELD_MAX_LEN = 64


class ProjectStatus(enum.StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    CLOSED = "closed"


def respondent_fields_problem(fields: list[str]) -> str | None:
    """Respondent profile fields collected with every survey (e.g. "age", "area")."""
    if len(fields) > MAX_RESPONDENT_FIELDS:
        return f"at most {MAX_RESPONDENT_FIELDS} fields"
    cleaned = [f.strip() for f in fields]
    if any(not f or len(f) > FIELD_MAX_LEN for f in cleaned):
        return f"each field must be 1-{FIELD_MAX_LEN} characters"
    if len({f.lower() for f in cleaned}) != len(cleaned):
        return "fields must be unique"
    return None


def normalize_tags(tags: list[str]) -> list[str]:
    """Trim, lowercase and de-duplicate tags, keeping their order."""
    out: list[str] = []
    for t in tags:
        t = " ".join(t.split()).lower()
        if t and t not in out:
            out.append(t)
    return out


def tags_problem(tags: list[str]) -> str | None:
    if len(tags) > MAX_TAGS:
        return f"at most {MAX_TAGS} tags"
    if any(len(t) > TAG_MAX_LEN for t in tags):
        return f"each tag must be at most {TAG_MAX_LEN} characters"
    return None


def date_range_problem(starts_on: date | None, ends_on: date | None) -> str | None:
    if starts_on and ends_on and ends_on < starts_on:
        return "ends_on must not be before starts_on"
    return None


def assignment_in_force(active: bool, starts_on: date | None, ends_on: date | None, today: date) -> bool:
    """A surveyor works on a project only while the assignment is active and within its dates."""
    if not active:
        return False
    if starts_on and today < starts_on:
        return False
    return not (ends_on and today > ends_on)


def surveyor_can_work_on(project_status: ProjectStatus, assignment_ok: bool) -> bool:
    """Surveyors see and collect for a project only if it is active and they are assigned."""
    return ProjectStatus(project_status) == ProjectStatus.ACTIVE and assignment_ok
