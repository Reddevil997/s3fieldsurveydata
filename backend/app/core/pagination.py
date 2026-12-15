"""Cursor pagination used by every list endpoint.

Clients pass `cursor` and `limit` (1..200, default 50); responses are Page[T] with `next_cursor`.
Cursors are opaque base64 of "<iso timestamp>|<uuid>" ordered by (created_at DESC, id DESC).
"""

import base64
import uuid
from datetime import datetime

from pydantic import BaseModel
from sqlalchemy import Select, and_, or_

from app.core.errors import ValidationFailed

DEFAULT_LIMIT = 50
MAX_LIMIT = 200


class Page[T](BaseModel):
    items: list[T]
    next_cursor: str | None = None


def encode_cursor(ts: datetime, id_: uuid.UUID) -> str:
    return base64.urlsafe_b64encode(f"{ts.isoformat()}|{id_}".encode()).decode()


def decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        ts, id_ = base64.urlsafe_b64decode(cursor.encode()).decode().split("|")
        return datetime.fromisoformat(ts), uuid.UUID(id_)
    except Exception as exc:  # noqa: BLE001
        raise ValidationFailed("Invalid cursor", [{"field": "cursor", "issue": "malformed"}]) from exc


def clamp_limit(limit: int | None) -> int:
    if limit is None:
        return DEFAULT_LIMIT
    return max(1, min(MAX_LIMIT, limit))


def paginate(stmt: Select, ts_col, id_col, cursor: str | None, limit: int | None):
    """Apply keyset pagination; returns (stmt, limit). Caller fetches limit+1 rows."""
    lim = clamp_limit(limit)
    if cursor:
        ts, id_ = decode_cursor(cursor)
        stmt = stmt.where(or_(ts_col < ts, and_(ts_col == ts, id_col < id_)))
    return stmt.order_by(ts_col.desc(), id_col.desc()).limit(lim + 1), lim


def build_page(rows: list, lim: int, to_item, ts_attr: str = "created_at") -> dict:
    more = len(rows) > lim
    rows = rows[:lim]
    nxt = encode_cursor(getattr(rows[-1], ts_attr), rows[-1].id) if more and rows else None
    return {"items": [to_item(r) for r in rows], "next_cursor": nxt}
