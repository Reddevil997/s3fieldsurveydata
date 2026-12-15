import pytest

from app.modules.files import domain as d
from app.modules.files.domain import Purpose


@pytest.mark.parametrize("purpose,ct,ok", [
    (Purpose.RECORDING, "audio/webm;codecs=opus", True),
    (Purpose.RECORDING, "audio/mp4", True),
    (Purpose.RECORDING, "video/webm", True),
    (Purpose.RECORDING, "image/png", False),
    (Purpose.VOICE_NOTE, "audio/ogg", True),
    (Purpose.VOICE_NOTE, "application/pdf", False),
    (Purpose.DOCUMENT, "application/pdf", True),
    (Purpose.DOCUMENT, "text/plain", True),
    (Purpose.DOCUMENT, "application/x-msdownload", False),
    (Purpose.ATTACHMENT, "image/jpeg", True),
    (Purpose.ATTACHMENT, "video/mp4", True),
    (Purpose.ATTACHMENT, "application/zip", False),
    (Purpose.EXPORT, "text/csv", False),
    (Purpose.ATTACHMENT, "not a mime", False),
])
def test_content_type_rules(purpose, ct, ok):
    assert (d.content_type_problem(purpose, ct) is None) is ok


def test_size_limits_depend_on_purpose():
    assert d.size_problem(Purpose.RECORDING, 400, 100, 500) is None
    assert d.size_problem(Purpose.ATTACHMENT, 400, 100, 500) is not None
    assert d.size_problem(Purpose.RECORDING, 501, 100, 500) is not None
    assert d.size_problem(Purpose.DOCUMENT, 0, 100, 500) is not None


def test_chunk_rules():
    assert d.chunk_problem(0, 0, 10, 20, 10) is None
    assert d.chunk_problem(5, 0, 10, 20, 10)[0] == "offset"
    assert d.chunk_problem(0, 0, 11, 20, 10)[0] == "invalid"
    assert d.chunk_problem(15, 15, 10, 20, 10)[0] == "invalid"
    assert d.chunk_problem(0, 0, 0, 20, 10)[0] == "invalid"


def test_safe_filename():
    assert d.safe_filename("../../etc/passwd") == "passwd"
    assert d.safe_filename("C:\\Users\\x\\photo 1.jpg") == "photo 1.jpg"
    assert d.safe_filename('a"b\x00.txt') == "ab.txt"
    assert d.safe_filename("...") == "file"


def test_read_permission():
    base = dict(is_admin=False, is_owner=False, linked_to_own_survey=False,
                in_assigned_project_documents=False)
    assert not d.may_read_file(**base)
    for k in base:
        assert d.may_read_file(**{**base, k: True})


def test_parse_range():
    assert d.parse_range(None, 100) is None
    assert d.parse_range("bytes=0-9", 100) == (0, 9)
    assert d.parse_range("bytes=90-", 100) == (90, 99)
    assert d.parse_range("bytes=-10", 100) == (90, 99)
    assert d.parse_range("bytes=50-500", 100) == (50, 99)
    for bad in ("bytes=100-", "bytes=5-1", "items=0-1", "bytes=-"):
        with pytest.raises(ValueError):
            d.parse_range(bad, 100)
