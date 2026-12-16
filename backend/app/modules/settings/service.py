"""Runtime settings use cases. Each public method is one transaction."""

from sqlalchemy.orm import Session

from app.core import audit
from app.core.config import Settings
from app.core.errors import Forbidden, ValidationFailed
from app.modules.identity.domain import Action, Actor
from app.modules.settings import domain
from app.modules.settings.repository import SettingsRepository


def effective_settings(session: Session, base: Settings) -> Settings:
    """The settings in force: .env values with the database overrides applied."""
    overrides = SettingsRepository(session).overrides()
    if not overrides:
        return base
    merged = domain.merge(base.model_dump(), overrides)
    return base.model_copy(update={k: merged[k] for k in overrides if k in domain.SPECS})


class SettingsService:
    def __init__(self, session: Session, base: Settings):
        self.s = session
        self.base = base
        self.repo = SettingsRepository(session)

    def _require(self, actor: Actor) -> None:
        if not actor.can(Action.SETTINGS):
            raise Forbidden("Only Superroot can change settings")

    def get(self, actor: Actor) -> dict:
        self._require(actor)
        overrides = self.repo.overrides()
        base = self.base.model_dump()
        effective = domain.merge(base, overrides)
        return {
            "groups": [{"key": k, "label": label} for k, label in domain.GROUPS],
            "items": domain.describe(effective, overrides, base),
        }

    def update(self, actor: Actor, changes: dict) -> dict:
        self._require(actor)
        clean, errors = domain.validate(changes)
        if errors:
            raise ValidationFailed("Invalid settings", errors)
        overrides = self.repo.overrides()
        proposed = dict(overrides)
        for key, value in clean.items():
            if value is None:
                proposed.pop(key, None)
            else:
                proposed[key] = value
        if errors := domain.cross_check(domain.merge(self.base.model_dump(), proposed)):
            raise ValidationFailed("Invalid settings", errors)
        for key, value in clean.items():
            if value is None:
                self.repo.remove(key)
            else:
                self.repo.put(key, value, actor.user_id)
        # Secrets are audited by name only, never by value.
        audit.record(self.s, actor, "settings.update", "settings", None,
                     changed=sorted(clean), reset=sorted(k for k, v in clean.items() if v is None))
        self.s.commit()
        return self.get(actor)
