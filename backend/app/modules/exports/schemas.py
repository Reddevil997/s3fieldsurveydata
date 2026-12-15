import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class ExportRequest(BaseModel):
    project_id: uuid.UUID
    date_from: date | None = Field(default=None, alias="from")
    date_to: date | None = Field(default=None, alias="to")
    format: Literal["xlsx", "csv"] = "xlsx"

    model_config = {"populate_by_name": True}


class ExportResponse(BaseModel):
    file_id: uuid.UUID
    filename: str
    rows: int
