"""Identity rules: roles, the permission matrix and account-management rules.

Pure Python. No FastAPI or SQLAlchemy imports (enforced by tests/unit/test_layering.py).
"""

import enum
import re
from dataclasses import dataclass
from uuid import UUID


class Role(enum.StrEnum):
    SUPERROOT = "superroot"
    ADMIN = "admin"
    ASSISTANT_ADMIN = "assistant_admin"
    SURVEYOR = "surveyor"


ADMIN_ROLES = frozenset({Role.SUPERROOT, Role.ADMIN, Role.ASSISTANT_ADMIN})


class Action(enum.StrEnum):
    MANAGE_SURVEYORS = "users.manage_surveyors"
    MANAGE_ADMINS = "users.manage_admins"          # create/edit Admin accounts
    MANAGE_ASSISTANT_ADMINS = "users.manage_assistant_admins"
    PROJECTS_EDIT = "projects.edit"
    QUESTIONNAIRES_EDIT = "questionnaires.edit"
    QUESTIONNAIRES_APPROVE = "questionnaires.approve"
    ASSIGN_SURVEYORS = "projects.assign"
    DELETE_DATA = "data.delete"                    # projects, surveys, respondent data
    VIEW_ALL_SURVEYS = "surveys.view_all"
    VIEW_ALL_LOCATIONS = "locations.view_all"
    EXPORT = "exports.create"
    USE_CONNECTOR = "connector.use"
    SETTINGS = "settings.manage"                   # settings, backups, audit log
    COLLECT = "surveys.collect"                    # surveyor field work


_MATRIX: dict[Role, frozenset[Action]] = {
    Role.SUPERROOT: frozenset(Action) - {Action.COLLECT},
    # All three admin roles manage every non-superroot account (owner decision, 16 Dec 2026).
    Role.ADMIN: frozenset(
        {
            Action.MANAGE_SURVEYORS, Action.MANAGE_ASSISTANT_ADMINS, Action.MANAGE_ADMINS,
            Action.PROJECTS_EDIT,
            Action.QUESTIONNAIRES_EDIT, Action.QUESTIONNAIRES_APPROVE, Action.ASSIGN_SURVEYORS,
            Action.DELETE_DATA, Action.VIEW_ALL_SURVEYS, Action.VIEW_ALL_LOCATIONS, Action.EXPORT,
            Action.USE_CONNECTOR,
        }
    ),
    Role.ASSISTANT_ADMIN: frozenset(
        {
            Action.MANAGE_SURVEYORS, Action.MANAGE_ASSISTANT_ADMINS, Action.MANAGE_ADMINS,
            Action.PROJECTS_EDIT, Action.QUESTIONNAIRES_EDIT,
            Action.QUESTIONNAIRES_APPROVE, Action.ASSIGN_SURVEYORS, Action.VIEW_ALL_SURVEYS,
            Action.VIEW_ALL_LOCATIONS, Action.EXPORT, Action.USE_CONNECTOR,
        }
    ),
    Role.SURVEYOR: frozenset({Action.COLLECT}),
}


def allowed_actions(role: Role) -> frozenset[Action]:
    return _MATRIX[role]


def can(role: Role, action: Action) -> bool:
    return action in _MATRIX[role]


@dataclass(frozen=True)
class Actor:
    """The authenticated caller, as seen by every application service."""

    user_id: UUID
    role: Role
    via: str = "app"  # app | mcp

    def can(self, action: Action) -> bool:
        return can(self.role, action)

    @property
    def is_admin(self) -> bool:
        return self.role in ADMIN_ROLES


def action_for_managing(target_role: Role) -> Action | None:
    """Which permission is needed to create/edit/delete an account with target_role."""
    return {
        Role.SURVEYOR: Action.MANAGE_SURVEYORS,
        Role.ASSISTANT_ADMIN: Action.MANAGE_ASSISTANT_ADMINS,
        Role.ADMIN: Action.MANAGE_ADMINS,
        Role.SUPERROOT: None,  # superroot accounts are created only by the bootstrap command
    }[target_role]


def may_manage(actor: Actor, target_role: Role) -> bool:
    action = action_for_managing(target_role)
    return action is not None and actor.can(action)


USERNAME_RE = re.compile(r"^[a-z0-9._-]{3,64}$")


def username_problem(username: str) -> str | None:
    if not USERNAME_RE.match(username):
        return "3-64 characters: lowercase letters, digits, dot, underscore or hyphen"
    return None


def password_problem(password: str, min_length: int) -> str | None:
    if len(password) < min_length:
        return f"must be at least {min_length} characters"
    if password.isdigit() or password.isalpha():
        return "must mix letters and digits or symbols"
    return None
