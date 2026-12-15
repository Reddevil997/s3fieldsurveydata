"""Questionnaire definition format, answer validation with branching, and lifecycle rules."""

import copy

import pytest

from app.modules.questionnaires.domain import (
    VersionStatus,
    editable,
    transition,
    validate_answers,
    validate_definition,
    visible_questions,
)

VALID = {
    "schema": 1,
    "languages": ["en", "te", "hi"],
    "sections": [
        {
            "key": "intro",
            "title": {"en": "About you", "te": "మీ గురించి", "hi": "आपके बारे में"},
            "questions": [
                {"key": "uses_product", "type": "single_choice", "text": {"en": "Do you use X?"},
                 "required": True,
                 "options": [{"value": "yes", "label": {"en": "Yes"}}, {"value": "no", "label": {"en": "No"}}]},
                {"key": "how_often", "type": "single_choice", "text": {"en": "How often?"}, "required": True,
                 "options": [{"value": "daily", "label": {"en": "Daily"}}, {"value": "weekly", "label": {"en": "Weekly"}}],
                 "show_if": {"question": "uses_product", "op": "equals", "value": "yes"}},
                {"key": "features", "type": "multi_choice", "text": {"en": "Features"}, "max_selected": 2,
                 "options": [{"value": "a", "label": {"en": "A"}}, {"value": "b", "label": {"en": "B"}},
                             {"value": "c", "label": {"en": "C"}}]},
                {"key": "why_a", "type": "short_text", "text": {"en": "Why A?"}, "required": True,
                 "show_if": {"question": "features", "op": "includes", "value": "a"}},
                {"key": "score", "type": "rating", "text": {"en": "Score"}, "min": 1, "max": 10},
                {"key": "age", "type": "number", "text": {"en": "Age"}, "min": 0, "max": 120},
                {"key": "senior_note", "type": "long_text", "text": {"en": "Note"},
                 "show_if": {"question": "age", "op": "gt", "value": 60}},
                {"key": "region", "type": "single_choice", "text": {"en": "Region"},
                 "options": [{"value": "n", "label": {"en": "N"}}, {"value": "s", "label": {"en": "S"}}]},
                {"key": "north_detail", "type": "short_text", "text": {"en": "Detail"},
                 "show_if": {"question": "region", "op": "in", "value": ["n"]}},
            ],
        }
    ],
}


def defn(**patch):
    d = copy.deepcopy(VALID)
    q = d["sections"][0]["questions"]
    for k, v in patch.items():
        idx, field = k.split("__")
        q[int(idx[1:])][field] = v
    return d


def paths(errors):
    return {e["path"] for e in errors}


def test_valid_definition_has_no_errors():
    assert validate_definition(VALID) == []


@pytest.mark.parametrize("bad, path", [
    ("x", ""),
    ({"schema": 2, "sections": VALID["sections"]}, "schema"),
    ({"schema": 1, "sections": []}, "sections"),
    ({"schema": 1, "languages": ["fr"], "sections": VALID["sections"]}, "languages"),
])
def test_top_level_shape(bad, path):
    assert path in paths(validate_definition(bad))


def test_key_format_and_uniqueness():
    assert "sections[0].questions[0].key" in paths(validate_definition(defn(q0__key="Bad-Key")))
    assert "sections[0].questions[1].key" in paths(validate_definition(defn(q1__key="uses_product")))
    d = copy.deepcopy(VALID)
    d["sections"].append({"key": "intro", "title": {"en": "T"},
                          "questions": [{"key": "zz", "type": "short_text", "text": {"en": "Z"}}]})
    assert "sections[1].key" in paths(validate_definition(d))


def test_english_text_required_and_language_codes():
    assert "sections[0].questions[0].text.en" in paths(validate_definition(defn(q0__text={"te": "x"})))
    assert "sections[0].questions[0].text.fr" in paths(validate_definition(defn(q0__text={"en": "x", "fr": "y"})))


def test_type_and_options_rules():
    assert "sections[0].questions[0].type" in paths(validate_definition(defn(q0__type="date")))
    assert "sections[0].questions[0].options" in paths(validate_definition(defn(q0__options=[])))
    dup = [{"value": "a", "label": {"en": "A"}}, {"value": "a", "label": {"en": "B"}}]
    assert "sections[0].questions[0].options[1].value" in paths(validate_definition(defn(q0__options=dup)))
    assert "sections[0].questions[4].options" in paths(validate_definition(defn(q4__options=dup)))
    assert "sections[0].questions[2].max_selected" in paths(validate_definition(defn(q2__max_selected=0)))


def test_bounds_rules():
    assert "sections[0].questions[4].min" in paths(validate_definition(defn(q4__min=1.5)))
    assert "sections[0].questions[5].min" in paths(validate_definition(defn(q5__min=200)))
    assert validate_definition(defn(q5__min=0.5)) == []


def test_show_if_rules():
    later = {"question": "age", "op": "equals", "value": 1}
    assert "sections[0].questions[1].show_if.question" in paths(validate_definition(defn(q1__show_if=later)))
    self_ref = {"question": "how_often", "op": "equals", "value": "x"}
    assert "sections[0].questions[1].show_if.question" in paths(validate_definition(defn(q1__show_if=self_ref)))
    bad_op = {"question": "uses_product", "op": "like", "value": "y"}
    assert "sections[0].questions[1].show_if.op" in paths(validate_definition(defn(q1__show_if=bad_op)))
    inc = {"question": "uses_product", "op": "includes", "value": "y"}
    assert "sections[0].questions[1].show_if.op" in paths(validate_definition(defn(q1__show_if=inc)))
    gt = {"question": "uses_product", "op": "gt", "value": 3}
    assert "sections[0].questions[1].show_if.op" in paths(validate_definition(defn(q1__show_if=gt)))
    in_ = {"question": "uses_product", "op": "in", "value": "yes"}
    assert "sections[0].questions[1].show_if.value" in paths(validate_definition(defn(q1__show_if=in_)))


GOOD = {"uses_product": "yes", "how_often": "daily", "features": ["a"], "why_a": "fast", "score": 7, "age": 30}


def test_valid_answers():
    assert validate_answers(VALID, GOOD) == []
    assert validate_answers(VALID, {"uses_product": "no"}) == []


def test_required_only_when_shown():
    assert paths(validate_answers(VALID, {})) == {"answers.uses_product"}
    assert paths(validate_answers(VALID, {"uses_product": "yes"})) == {"answers.how_often"}
    assert "answers.why_a" in paths(validate_answers(VALID, {"uses_product": "no", "features": ["a"]}))


def test_hidden_questions_must_not_be_answered():
    errs = validate_answers(VALID, {"uses_product": "no", "how_often": "daily"})
    assert paths(errs) == {"answers.how_often"}
    assert "hidden" in errs[0]["issue"]
    assert paths(validate_answers(VALID, {"uses_product": "no", "age": 30, "senior_note": "x"})) == {
        "answers.senior_note"}
    assert validate_answers(VALID, {"uses_product": "no", "age": 70, "senior_note": "x"}) == []
    assert validate_answers(VALID, {"uses_product": "no", "region": "n", "north_detail": "x"}) == []
    assert paths(validate_answers(VALID, {"uses_product": "no", "region": "s", "north_detail": "x"})) == {
        "answers.north_detail"}


def test_empty_values_count_as_unanswered():
    assert validate_answers(VALID, {"uses_product": "no", "how_often": None, "why_a": "  "}) == []


def test_unknown_key_rejected():
    assert paths(validate_answers(VALID, {"uses_product": "no", "nope": 1})) == {"answers.nope"}
    assert paths(validate_answers(VALID, ["x"])) == {"answers"}


@pytest.mark.parametrize("key, value", [
    ("uses_product", "maybe"), ("uses_product", ["yes"]),
    ("features", "a"), ("features", ["z"]), ("features", ["a", "a"]), ("features", ["a", "b", "c"]),
    ("score", 11), ("score", 0), ("score", 7.5), ("score", True), ("score", "7"),
    ("age", -1), ("age", 121), ("age", "30"),
    ("why_a", 5), ("why_a", "x" * 501),
])
def test_type_checks(key, value):
    answers = dict(GOOD, **{key: value})
    assert f"answers.{key}" in paths(validate_answers(VALID, answers))


def test_default_rating_bounds():
    d = defn(q4__min=None)
    del d["sections"][0]["questions"][4]["min"]
    del d["sections"][0]["questions"][4]["max"]
    assert validate_answers(d, dict(GOOD, score=5)) == []
    assert validate_answers(d, dict(GOOD, score=6)) != []


def test_chained_conditions_hide_dependants():
    d = copy.deepcopy(VALID)
    d["sections"][0]["questions"].append(
        {"key": "freq_reason", "type": "short_text", "text": {"en": "Why?"}, "required": True,
         "show_if": {"question": "how_often", "op": "not_equals", "value": "daily"}})
    # how_often hidden → its dependant hidden too, so not required
    assert validate_answers(d, {"uses_product": "no"}) == []
    assert "freq_reason" in [q["key"] for q in visible_questions(d, {"uses_product": "yes", "how_often": "weekly"})]


def test_lifecycle_transitions():
    D, P, A, R = (VersionStatus.DRAFT, VersionStatus.PENDING_APPROVAL, VersionStatus.APPROVED,
                  VersionStatus.RETIRED)
    assert transition("submit", D) == P
    assert transition("submit", P) is None
    assert transition("approve", P) == A
    assert transition("approve", D) == A
    assert transition("approve", A) is None
    assert transition("approve", R) is None
    assert transition("reject", P) == D
    assert transition("reject", D) is None
    assert editable(D, False) and not editable(D, True) and not editable(P, False)
