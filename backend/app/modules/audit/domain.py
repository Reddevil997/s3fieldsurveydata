"""Audit log access rules.

Pure Python. No FastAPI or SQLAlchemy imports (enforced by tests/unit/test_layering.py).
"""

from app.modules.identity.domain import Action, Actor


def may_read_audit(actor: Actor) -> bool:
    """Only superroot (the settings/audit permission) reads the audit log."""
    return actor.can(Action.SETTINGS)
