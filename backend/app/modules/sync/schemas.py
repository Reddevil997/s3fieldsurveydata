import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ReceiptOut(BaseModel):
    client_id: uuid.UUID
    item_type: str
    status: Literal["accepted", "rejected"]
    server_id: str | None
    error: dict | None
    created_at: datetime


class StatusRequest(BaseModel):
    client_ids: list[uuid.UUID] = Field(max_length=500)


class StatusItem(BaseModel):
    client_id: uuid.UUID
    status: Literal["accepted", "rejected", "unknown"]
    server_id: str | None
    error: dict | None
