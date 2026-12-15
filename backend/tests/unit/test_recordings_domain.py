from datetime import UTC, datetime, timedelta

from app.modules.recordings import domain as d


def test_initial_status():
    assert d.initial_status("none") == "disabled"
    assert d.initial_status("") == "disabled"
    assert d.initial_status("whisper") == "pending"


def test_may_retry():
    now = datetime.now(UTC)
    assert d.may_retry("failed", now, now)
    assert d.may_retry("done", now, now)
    assert d.may_retry("disabled", now, now)
    assert not d.may_retry("pending", now - timedelta(minutes=5), now)
    assert d.may_retry("pending", now - timedelta(minutes=31), now)


def test_duration_problem():
    assert d.duration_problem(None) is None
    assert d.duration_problem(60.5) is None
    assert d.duration_problem(-1) is not None
    assert d.duration_problem(d.MAX_DURATION_SECONDS + 1) is not None


def test_languages():
    assert d.locale_for("te") == "te-IN" and d.locale_for("hi") == "hi-IN"
    assert d.locale_for(None) is None
    assert d.app_language("te-IN") == "te"
    assert d.app_language("Telugu") == "te"
    assert d.app_language("hi") == "hi"
    assert d.app_language(None) is None


def test_segments():
    segs = d.normalize_segments([{"start": 2, "end": 3, "text": " b "}, {"start": 0, "end": 1, "text": "a"},
                                 {"start": 1, "text": ""}, {"text": "c"}])
    assert [s["text"] for s in segs] == ["a", "b", "c"]
    assert segs[0] == {"speaker": None, "start": 0.0, "end": 1.0, "text": "a"}
    assert d.join_text(segs) == "a b c"
