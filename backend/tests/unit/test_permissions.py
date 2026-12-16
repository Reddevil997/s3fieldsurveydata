"""The permission matrix from the design plan, as executable rules."""

import uuid

import pytest

from app.modules.identity.domain import Action, Actor, Role, can, may_manage

A = Action
EXPECTED = {
    A.MANAGE_SURVEYORS: {Role.SUPERROOT, Role.ADMIN, Role.ASSISTANT_ADMIN},
    A.MANAGE_ADMINS: {Role.SUPERROOT, Role.ADMIN, Role.ASSISTANT_ADMIN},
    A.MANAGE_ASSISTANT_ADMINS: {Role.SUPERROOT, Role.ADMIN, Role.ASSISTANT_ADMIN},
    A.PROJECTS_EDIT: {Role.SUPERROOT, Role.ADMIN, Role.ASSISTANT_ADMIN},
    A.QUESTIONNAIRES_EDIT: {Role.SUPERROOT, Role.ADMIN, Role.ASSISTANT_ADMIN},
    A.QUESTIONNAIRES_APPROVE: {Role.SUPERROOT, Role.ADMIN, Role.ASSISTANT_ADMIN},
    A.ASSIGN_SURVEYORS: {Role.SUPERROOT, Role.ADMIN, Role.ASSISTANT_ADMIN},
    A.DELETE_DATA: {Role.SUPERROOT, Role.ADMIN},
    A.VIEW_ALL_SURVEYS: {Role.SUPERROOT, Role.ADMIN, Role.ASSISTANT_ADMIN},
    A.VIEW_ALL_LOCATIONS: {Role.SUPERROOT, Role.ADMIN, Role.ASSISTANT_ADMIN},
    A.EXPORT: {Role.SUPERROOT, Role.ADMIN, Role.ASSISTANT_ADMIN},
    A.USE_CONNECTOR: {Role.SUPERROOT, Role.ADMIN, Role.ASSISTANT_ADMIN},
    A.SETTINGS: {Role.SUPERROOT},
    A.COLLECT: {Role.SURVEYOR},
}


@pytest.mark.parametrize("action", list(Action))
@pytest.mark.parametrize("role", list(Role))
def test_matrix(role, action):
    assert can(role, action) == (role in EXPECTED[action])


def test_nobody_manages_superroot():
    for r in Role:
        assert not may_manage(Actor(uuid.uuid4(), r), Role.SUPERROOT)
