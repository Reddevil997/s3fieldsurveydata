import uuid

from app.modules.insights import domain as d


def test_entry_problems():
    assert d.entry_problems("note", "hello", None, 0) == []
    assert d.entry_problems("note", "", None, 1) == []  # attachment-only note
    assert d.entry_problems("chat", "  ", None, 0)[0]["field"] == "text"
    assert d.entry_problems("voice", None, None, 0)[0]["field"] == "audio_file_id"
    assert d.entry_problems("voice", None, uuid.uuid4(), 0) == []
    assert d.entry_problems("note", "x", uuid.uuid4(), 0)[0]["field"] == "audio_file_id"
    assert d.entry_problems("other", "x", None, 0)[0]["field"] == "kind"
    assert d.entry_problems("note", "x" * (d.MAX_TEXT + 1), None, 0)[0]["field"] == "text"
    assert d.entry_problems("note", "x", None, d.MAX_ATTACHMENTS + 1)[0]["field"] == "attachments"


def test_edit_problem():
    assert d.edit_problem("note", "new", False) is None
    assert d.edit_problem("note", " ", False) is not None
    assert d.edit_problem("note", " ", True) is None
    assert d.edit_problem("voice", "", False) is None


def test_permissions():
    assert d.may_view(is_admin=True, is_survey_owner=False)
    assert d.may_view(is_admin=False, is_survey_owner=True)
    assert not d.may_view(is_admin=False, is_survey_owner=False)
    assert d.may_post(is_admin=False, is_survey_owner=True, is_reply=False)
    assert d.may_post(is_admin=True, is_survey_owner=False, is_reply=True)
    assert not d.may_post(is_admin=True, is_survey_owner=False, is_reply=False)
    assert not d.may_post(is_admin=False, is_survey_owner=False, is_reply=True)
    assert d.may_edit(is_author=True, deleted=False)
    assert not d.may_edit(is_author=True, deleted=True)
    assert not d.may_edit(is_author=False, deleted=False)
    assert d.may_delete(is_author=False, is_admin=True)
    assert not d.may_delete(is_author=False, is_admin=False)
    assert not d.may_attach(is_author=False, deleted=False)
    assert d.may_remove_attachment(is_entry_author=False, is_admin=True)
    assert not d.may_remove_attachment(is_entry_author=False, is_admin=False)


def test_visible_in_thread():
    assert d.visible_in_thread(False, False)
    assert d.visible_in_thread(True, True)
    assert not d.visible_in_thread(True, False)
