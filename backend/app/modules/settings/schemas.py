from typing import Any, Literal

from pydantic import BaseModel


class SettingItem(BaseModel):
    key: str
    group: Literal["field", "team", "security", "transcription", "uploads"]
    label: str
    help: str
    kind: Literal["int", "str", "choice", "languages", "timezone", "url"]
    min: int | None
    max: int | None
    unit: str
    choices: list[str]
    secret: bool
    value: Any
    default: Any
    has_value: bool
    overridden: bool


class SettingGroup(BaseModel):
    key: str
    label: str


class SettingsOut(BaseModel):
    groups: list[SettingGroup]
    items: list[SettingItem]


class SettingsUpdate(BaseModel):
    """Keys to change. A value of null resets that setting to the server default (.env)."""

    changes: dict[str, Any]
