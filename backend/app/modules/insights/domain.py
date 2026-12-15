"""Field Insights rules. Pure Python.

Each survey has an editable Field Insights thread: notes, voice notes (transcribed) and chat-style
entries, with threaded replies, a revision on every edit, and attachments.
"""

KINDS = frozenset({"note", "voice", "chat"})
MAX_TEXT = 20000
MAX_ATTACHMENTS = 20
MAX_CAPTION = 500


def entry_problems(kind: str, text: str | None, audio_file_id, attachments_count: int) -> list[dict]:
    problems = []
    text = (text or "").strip()
    if kind not in KINDS:
        problems.append({"field": "kind", "issue": "must be note, voice or chat"})
    if kind in ("note", "chat") and not text and attachments_count == 0:
        problems.append({"field": "text", "issue": "required unless attachments are given"})
    if kind == "voice" and audio_file_id is None:
        problems.append({"field": "audio_file_id", "issue": "required for voice entries"})
    if kind != "voice" and audio_file_id is not None:
        problems.append({"field": "audio_file_id", "issue": "only voice entries carry audio"})
    if len(text) > MAX_TEXT:
        problems.append({"field": "text", "issue": f"at most {MAX_TEXT} characters"})
    if attachments_count > MAX_ATTACHMENTS:
        problems.append({"field": "attachments", "issue": f"at most {MAX_ATTACHMENTS} per entry"})
    return problems


def edit_problem(kind: str, text: str, has_attachments: bool) -> str | None:
    t = text.strip()
    if len(t) > MAX_TEXT:
        return f"at most {MAX_TEXT} characters"
    if kind in ("note", "chat") and not t and not has_attachments:
        return "cannot be empty"
    return None


def may_view(*, is_admin: bool, is_survey_owner: bool) -> bool:
    """Surveyors see only their own surveys' insights; admins see all."""
    return is_admin or is_survey_owner


def may_post(*, is_admin: bool, is_survey_owner: bool, is_reply: bool) -> bool:
    """The survey's surveyor writes entries and replies; admins read everything and reply."""
    if is_survey_owner:
        return True
    return is_admin and is_reply


def may_edit(*, is_author: bool, deleted: bool) -> bool:
    return is_author and not deleted


def may_delete(*, is_author: bool, is_admin: bool) -> bool:
    return is_author or is_admin


def may_attach(*, is_author: bool, deleted: bool) -> bool:
    return is_author and not deleted


def may_remove_attachment(*, is_entry_author: bool, is_admin: bool) -> bool:
    return is_entry_author or is_admin


def visible_in_thread(deleted: bool, has_live_replies: bool) -> bool:
    """Deleted entries disappear unless replies hang off them (then shown as a placeholder)."""
    return not deleted or has_live_replies
