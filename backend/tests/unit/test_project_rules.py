from datetime import date

from app.modules.projects.domain import (
    assignment_in_force,
    date_range_problem,
    normalize_tags,
    respondent_fields_problem,
    surveyor_can_work_on,
    tags_problem,
)

D = date(2026, 12, 16)


def test_respondent_fields():
    assert respondent_fields_problem(["age", "area"]) is None
    assert respondent_fields_problem(["age", "Age"]) is not None
    assert respondent_fields_problem([""]) is not None
    assert respondent_fields_problem(["x" * 65]) is not None
    assert respondent_fields_problem([f"f{i}" for i in range(31)]) is not None


def test_tags():
    assert normalize_tags([" Market  Size ", "market size", "", "Telugu"]) == ["market size", "telugu"]
    assert tags_problem(["a"] * 21) is not None
    assert tags_problem(["x" * 51]) is not None
    assert tags_problem(["ok"]) is None


def test_dates_and_assignment_in_force():
    assert date_range_problem(D, date(2026, 12, 15)) is not None
    assert date_range_problem(D, D) is None and date_range_problem(None, D) is None
    assert assignment_in_force(True, None, None, D)
    assert not assignment_in_force(False, None, None, D)
    assert not assignment_in_force(True, date(2026, 12, 17), None, D)
    assert not assignment_in_force(True, None, date(2026, 12, 15), D)
    assert assignment_in_force(True, D, D, D)


def test_surveyor_needs_active_project_and_assignment():
    assert surveyor_can_work_on("active", True)
    assert not surveyor_can_work_on("draft", True)
    assert not surveyor_can_work_on("closed", True)
    assert not surveyor_can_work_on("active", False)
