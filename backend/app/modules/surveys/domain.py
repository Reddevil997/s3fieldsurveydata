"""Survey rules: who may submit what, respondent codes, location flags and visibility.

Pure Python. No FastAPI or SQLAlchemy imports (enforced by tests/unit/test_layering.py).
Answer validation itself is owned by the questionnaires module (`validate_answers`).
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from app.modules.identity.domain import Action, Actor
from app.modules.locations.domain import MAX_CLOCK_SKEW, LatLng, distance_m

TRAIL_WINDOW = timedelta(minutes=30)
FLAG_FAR_FROM_TRAIL = "far_from_trail"
FLAG_MOCK_LOCATION = "mock_location"
FLAG_NO_LOCATION = "no_location"
PROFILE_VALUE_MAX = 500


def respondent_code(sequence: int) -> str:
    """Pseudonymous respondent code, unique within a project: R-000001, R-000002, ..."""
    return f"R-{sequence:06d}"


def assignment_covers(active: bool, starts_on: date | None, ends_on: date | None, day: date) -> bool:
    """An assignment allows field work on `day` when active and within its optional date range."""
    if not active:
        return False
    if starts_on and day < starts_on:
        return False
    return not (ends_on and day > ends_on)


@dataclass(frozen=True)
class SubmitContext:
    project_status: str | None          # None when the project does not exist or is deleted
    assignment: tuple[bool, date | None, date | None] | None   # (active, starts_on, ends_on)
    version_status: str | None          # None when the version does not exist
    version_project_matches: bool
    day: date                           # local day the survey was taken


def submit_problems(ctx: SubmitContext) -> list[dict]:
    """Why a surveyor may not submit this survey (empty when allowed). Each item is
    {"field", "issue", "kind"} where kind is not_found | forbidden | conflict."""
    if ctx.project_status is None:
        return [{"field": "project_id", "issue": "project not found", "kind": "not_found"}]
    if ctx.assignment is None or not assignment_covers(*ctx.assignment, ctx.day):
        return [{"field": "project_id", "issue": "you are not assigned to this project",
                 "kind": "forbidden"}]
    if ctx.project_status != "active":
        return [{"field": "project_id", "issue": "project is not active", "kind": "conflict"}]
    if ctx.version_status is None or not ctx.version_project_matches:
        return [{"field": "questionnaire_version_id",
                 "issue": "questionnaire version not found for this project", "kind": "not_found"}]
    if ctx.version_status != "approved":
        return [{"field": "questionnaire_version_id",
                 "issue": "only the currently approved questionnaire version accepts surveys",
                 "kind": "conflict"}]
    return []


def time_problems(started_at: datetime, submitted_at: datetime, now: datetime) -> list[dict]:
    errors = []
    for field, value in (("started_at", started_at), ("submitted_at", submitted_at)):
        if value.tzinfo is None:
            errors.append({"field": field, "issue": "must include a time zone"})
        elif value > now + MAX_CLOCK_SKEW:
            errors.append({"field": field, "issue": "is in the future"})
    if not errors and submitted_at < started_at:
        errors.append({"field": "submitted_at", "issue": "is before started_at"})
    return errors


def language_problem(language: str, definition_languages: list[str] | None,
                     configured: list[str]) -> str | None:
    allowed = definition_languages or configured
    if language not in allowed or language not in configured:
        return f"must be one of {sorted(set(allowed) & set(configured))}"
    return None


def profile_problems(profile: dict, allowed_fields: list[str]) -> list[dict]:
    """Respondent profile: only the project's respondent_fields, scalar values, bounded text."""
    errors = []
    allowed = set(allowed_fields or [])
    for key, value in profile.items():
        path = f"respondent.profile.{key}"
        if key not in allowed:
            errors.append({"field": path, "issue": "not a respondent field of this project"})
        elif value is not None and (isinstance(value, (dict, list))
                                    or (isinstance(value, str) and len(value) > PROFILE_VALUE_MAX)):
            errors.append({"field": path, "issue": f"must be text up to {PROFILE_VALUE_MAX} characters, "
                                                   "a number or a boolean"})
    return errors


@dataclass(frozen=True)
class TrailSample:
    point: LatLng
    mocked: bool


def survey_flags(location: LatLng | None, location_mocked: bool, trail: list[TrailSample],
                 threshold_m: float) -> list[str]:
    """Quality flags for a survey.

    - no_location: the device sent no position.
    - mock_location: the survey position, or any trail point within ±30 min, came from a mock provider.
    - far_from_trail: the survey position is more than `threshold_m` from every trail point
      recorded within ±30 min. With no trail points in the window there is nothing to compare,
      so the flag is not raised.
    """
    flags: list[str] = []
    if location is None:
        flags.append(FLAG_NO_LOCATION)
    if location_mocked or any(t.mocked for t in trail):
        flags.append(FLAG_MOCK_LOCATION)
    if location is not None and trail and min(distance_m(location, t.point) for t in trail) > threshold_m:
        flags.append(FLAG_FAR_FROM_TRAIL)
    return flags


def may_view(actor: Actor, surveyor_id) -> bool:
    return actor.can(Action.VIEW_ALL_SURVEYS) or actor.user_id == surveyor_id


def may_delete(actor: Actor) -> bool:
    return actor.can(Action.DELETE_DATA)
