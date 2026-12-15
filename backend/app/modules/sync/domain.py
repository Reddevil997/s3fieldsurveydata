"""Sync receipt rules: how a repeated device submission is answered.

Pure Python. No FastAPI or SQLAlchemy imports (enforced by tests/unit/test_layering.py).
"""

import enum
from uuid import UUID

MAX_STATUS_IDS = 500


class Replay(enum.StrEnum):
    NEW = "new"              # never seen: process it
    RETURN_STORED = "stored"  # accepted before: return the stored result (HTTP 200)
    RETRY = "retry"          # rejected before: forget the rejection and process again
    FOREIGN = "foreign"      # the client_id belongs to another user or another item type


def replay_decision(receipt_user_id: UUID | None, receipt_item_type: str | None,
                    receipt_status: str | None, user_id: UUID, item_type: str) -> Replay:
    """Decide what to do with a submission given the receipt already stored for its client_id."""
    if receipt_status is None:
        return Replay.NEW
    if receipt_user_id != user_id or receipt_item_type != item_type:
        return Replay.FOREIGN
    if receipt_status == "accepted":
        return Replay.RETURN_STORED
    return Replay.RETRY


def error_payload(code: str, message: str, details: list[dict] | None = None) -> dict:
    """The error stored on a rejected receipt (same shape as the API error body, minus request_id)."""
    return {"code": code, "message": message, "details": details or []}
