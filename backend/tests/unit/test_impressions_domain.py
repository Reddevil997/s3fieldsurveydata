import uuid

from app.modules.impressions import domain as d


def fields(problems):
    return {p["field"] for p in problems}


def test_impression_rules():
    sid = uuid.uuid4()
    assert d.impression_problems("survey", sid, "ok", {"interest": "high"}) == []
    assert d.impression_problems("project", None, "ok", None) == []
    assert fields(d.impression_problems("survey", None, "ok", None)) == {"survey_id"}
    assert fields(d.impression_problems("project", sid, "ok", None)) == {"survey_id"}
    assert fields(d.impression_problems("project", None, "  ", None)) == {"summary"}
    assert fields(d.impression_problems("other", None, "ok", None)) == {"scope"}
    assert fields(d.impression_problems("project", None, "ok", {"x": "y" * 70000})) == {"structured"}


def test_only_admins():
    assert d.may_manage(is_admin=True)
    assert not d.may_manage(is_admin=False)
