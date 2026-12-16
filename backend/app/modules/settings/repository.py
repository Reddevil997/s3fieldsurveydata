"""Persistence for runtime setting overrides."""

import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.settings import AppSetting


class SettingsRepository:
    def __init__(self, session: Session):
        self.s = session

    def overrides(self) -> dict:
        return {row.key: row.value for row in self.s.scalars(select(AppSetting))}

    def put(self, key: str, value, user_id: uuid.UUID) -> None:
        row = self.s.get(AppSetting, key)
        if row is None:
            self.s.add(AppSetting(key=key, value=value, updated_by_id=user_id))
        else:
            row.value = value
            row.updated_by_id = user_id

    def remove(self, key: str) -> None:
        self.s.execute(delete(AppSetting).where(AppSetting.key == key))
