"""Questionnaire rules: the definition format (docs/api/questionnaire-definition.md), answer
validation with branching, and the version lifecycle.

Pure Python. No FastAPI or SQLAlchemy imports (enforced by tests/unit/test_layering.py).
Both validators return a list of errors `{"path": str, "issue": str}`; an empty list means valid.
"""

import enum
import math
import re
from typing import Any

SCHEMA_VERSION = 1
LANGUAGES = ("en", "te", "hi")
KEY_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
QUESTION_TYPES = ("single_choice", "multi_choice", "rating", "short_text", "long_text", "number")
CHOICE_TYPES = ("single_choice", "multi_choice")
TEXT_TYPES = ("short_text", "long_text")
NUMERIC_TYPES = ("rating", "number")
OPS = ("equals", "not_equals", "in", "includes", "gt", "lt")
DEFAULT_RATING = (1, 5)
TEXT_MAX = {"short_text": 500, "long_text": 10_000}
SOURCES = ("manual", "claude")

Error = dict[str, str]


class VersionStatus(enum.StrEnum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    RETIRED = "retired"


def _err(path: str, issue: str) -> Error:
    return {"path": path, "issue": issue}


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _is_int(v: Any) -> bool:
    return _is_number(v) and float(v).is_integer()


def _check_text_map(value: Any, path: str, errors: list[Error]) -> None:
    if not isinstance(value, dict) or not value:
        errors.append(_err(path, "must be an object of language code to text"))
        return
    if not isinstance(value.get("en"), str) or not value["en"].strip():
        errors.append(_err(f"{path}.en", "English text is required"))
    for lang, text in value.items():
        if lang not in LANGUAGES:
            errors.append(_err(f"{path}.{lang}", f"unknown language; use one of {', '.join(LANGUAGES)}"))
        elif not isinstance(text, str):
            errors.append(_err(f"{path}.{lang}", "must be a string"))


def _check_bounds(q: dict, path: str, errors: list[Error], integer: bool) -> None:
    for b in ("min", "max"):
        if b in q and not (_is_int(q[b]) if integer else _is_number(q[b])):
            errors.append(_err(f"{path}.{b}", "must be an integer" if integer else "must be a number"))
    lo, hi = q.get("min"), q.get("max")
    if _is_number(lo) and _is_number(hi) and lo > hi:
        errors.append(_err(f"{path}.min", "must not be greater than max"))


def _check_show_if(cond: Any, path: str, earlier: dict[str, dict], errors: list[Error]) -> None:
    if not isinstance(cond, dict):
        errors.append(_err(path, "must be an object {question, op, value}"))
        return
    ref, op = cond.get("question"), cond.get("op")
    if ref not in earlier:
        errors.append(_err(f"{path}.question", "must name a question that appears earlier"))
        return
    if op not in OPS:
        errors.append(_err(f"{path}.op", f"must be one of {', '.join(OPS)}"))
        return
    if "value" not in cond:
        errors.append(_err(f"{path}.value", "is required"))
        return
    value, rtype = cond["value"], earlier[ref]["type"]
    if op == "in" and not isinstance(value, list):
        errors.append(_err(f"{path}.value", "must be a list for op 'in'"))
    if op == "includes" and rtype != "multi_choice":
        errors.append(_err(f"{path}.op", "'includes' applies only to multi_choice questions"))
    if op in ("gt", "lt") and (rtype not in NUMERIC_TYPES or not _is_number(value)):
        errors.append(_err(f"{path}.op", f"'{op}' needs a numeric question and a numeric value"))


def validate_definition(defn: Any) -> list[Error]:
    """Check a questionnaire definition against format v1."""
    errors: list[Error] = []
    if not isinstance(defn, dict):
        return [_err("", "definition must be an object")]
    if defn.get("schema") != SCHEMA_VERSION:
        errors.append(_err("schema", f"must be {SCHEMA_VERSION}"))
    langs = defn.get("languages", ["en"])
    if (not isinstance(langs, list) or not langs or "en" not in langs
            or any(lang not in LANGUAGES for lang in langs) or len(set(langs)) != len(langs)):
        errors.append(_err("languages", f"must be a list of distinct codes from {', '.join(LANGUAGES)} including en"))
    sections = defn.get("sections")
    if not isinstance(sections, list) or not sections:
        errors.append(_err("sections", "must be a non-empty list"))
        return errors

    seen: dict[str, dict] = {}  # questions in order, for show_if references
    section_keys: set[str] = set()
    n_questions = 0
    for si, sec in enumerate(sections):
        sp = f"sections[{si}]"
        if not isinstance(sec, dict):
            errors.append(_err(sp, "must be an object"))
            continue
        key = sec.get("key")
        if not isinstance(key, str) or not KEY_RE.match(key):
            errors.append(_err(f"{sp}.key", "must match ^[a-z][a-z0-9_]{0,63}$"))
        elif key in section_keys or key in seen:
            errors.append(_err(f"{sp}.key", f"duplicate key '{key}'"))
        else:
            section_keys.add(key)
        _check_text_map(sec.get("title"), f"{sp}.title", errors)
        questions = sec.get("questions")
        if not isinstance(questions, list) or not questions:
            errors.append(_err(f"{sp}.questions", "must be a non-empty list"))
            continue
        for qi, q in enumerate(questions):
            qp = f"{sp}.questions[{qi}]"
            n_questions += 1
            if not isinstance(q, dict):
                errors.append(_err(qp, "must be an object"))
                continue
            qkey, qtype = q.get("key"), q.get("type")
            key_ok = isinstance(qkey, str) and bool(KEY_RE.match(qkey))
            if not key_ok:
                errors.append(_err(f"{qp}.key", "must match ^[a-z][a-z0-9_]{0,63}$"))
            elif qkey in seen or qkey in section_keys:
                errors.append(_err(f"{qp}.key", f"duplicate key '{qkey}'"))
                key_ok = False
            if qtype not in QUESTION_TYPES:
                errors.append(_err(f"{qp}.type", f"must be one of {', '.join(QUESTION_TYPES)}"))
            _check_text_map(q.get("text"), f"{qp}.text", errors)
            if "required" in q and not isinstance(q["required"], bool):
                errors.append(_err(f"{qp}.required", "must be true or false"))
            if qtype in CHOICE_TYPES:
                opts = q.get("options")
                if not isinstance(opts, list) or len(opts) < 1:
                    errors.append(_err(f"{qp}.options", "must be a non-empty list"))
                else:
                    values: set[str] = set()
                    for oi, o in enumerate(opts):
                        op_ = f"{qp}.options[{oi}]"
                        if not isinstance(o, dict) or not isinstance(o.get("value"), str) or not o["value"]:
                            errors.append(_err(f"{op_}.value", "must be a non-empty string"))
                            continue
                        if o["value"] in values:
                            errors.append(_err(f"{op_}.value", f"duplicate option '{o['value']}'"))
                        values.add(o["value"])
                        _check_text_map(o.get("label"), f"{op_}.label", errors)
                if qtype == "multi_choice" and "max_selected" in q:
                    ms = q["max_selected"]
                    if not _is_int(ms) or ms < 1:
                        errors.append(_err(f"{qp}.max_selected", "must be a positive integer"))
            elif "options" in q:
                errors.append(_err(f"{qp}.options", f"not allowed for type {qtype}"))
            if qtype == "rating":
                _check_bounds(q, qp, errors, integer=True)
            elif qtype == "number":
                _check_bounds(q, qp, errors, integer=False)
            if "show_if" in q:
                _check_show_if(q["show_if"], f"{qp}.show_if", seen, errors)
            if key_ok and qtype in QUESTION_TYPES:
                seen[qkey] = q
    if n_questions == 0:
        errors.append(_err("sections", "must contain at least one question"))
    return errors


def iter_questions(defn: dict) -> list[dict]:
    """All questions of a (valid) definition, in order."""
    return [q for sec in defn.get("sections", []) for q in sec.get("questions", [])]


def question_keys(defn: dict) -> list[str]:
    return [q["key"] for q in iter_questions(defn)]


def condition_holds(cond: dict, answers: dict[str, Any]) -> bool:
    """Evaluate a show_if condition. A missing answer makes every condition false."""
    if cond["question"] not in answers:
        return False
    actual, op, value = answers[cond["question"]], cond["op"], cond["value"]
    if op == "equals":
        return actual == value
    if op == "not_equals":
        return actual != value
    if op == "in":
        return isinstance(value, list) and actual in value
    if op == "includes":
        return isinstance(actual, list) and value in actual
    if op in ("gt", "lt"):
        if not (_is_number(actual) and _is_number(value)):
            return False
        return actual > value if op == "gt" else actual < value
    return False


def visible_questions(defn: dict, answers: dict[str, Any]) -> list[dict]:
    """Questions shown for these answers. A question whose condition refers to a hidden question
    is hidden too, because hidden questions carry no answer."""
    shown: list[dict] = []
    effective: dict[str, Any] = {}
    for q in iter_questions(defn):
        cond = q.get("show_if")
        if cond is None or condition_holds(cond, effective):
            shown.append(q)
            if q["key"] in answers:
                effective[q["key"]] = answers[q["key"]]
    return shown


def _answer_problem(q: dict, v: Any) -> str | None:
    t = q["type"]
    if t == "single_choice":
        if not isinstance(v, str) or v not in {o["value"] for o in q["options"]}:
            return "must be one of the option values"
    elif t == "multi_choice":
        allowed = {o["value"] for o in q["options"]}
        if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
            return "must be a list of option values"
        if any(x not in allowed for x in v):
            return "contains a value that is not an option"
        if len(set(v)) != len(v):
            return "contains duplicate values"
        if q.get("max_selected") and len(v) > q["max_selected"]:
            return f"select at most {q['max_selected']}"
    elif t == "rating":
        lo, hi = q.get("min", DEFAULT_RATING[0]), q.get("max", DEFAULT_RATING[1])
        if not _is_int(v) or not lo <= v <= hi:
            return f"must be a whole number from {lo} to {hi}"
    elif t == "number":
        if not _is_number(v):
            return "must be a number"
        if "min" in q and v < q["min"]:
            return f"must be at least {q['min']}"
        if "max" in q and v > q["max"]:
            return f"must be at most {q['max']}"
    elif t in TEXT_TYPES:
        if not isinstance(v, str):
            return "must be text"
        if len(v) > TEXT_MAX[t]:
            return f"must be at most {TEXT_MAX[t]} characters"
    return None


def _is_empty(v: Any) -> bool:
    return v is None or (isinstance(v, str) and not v.strip()) or (isinstance(v, list) and not v)


def validate_answers(defn: dict, answers: Any) -> list[Error]:
    """Check submitted answers `{question_key: value}` against a valid definition.

    Rules: unknown keys are rejected; hidden questions must not be answered; required applies
    only to shown questions; each value must match its question type. Empty values (None, blank
    text, empty list) count as unanswered.
    """
    if not isinstance(answers, dict):
        return [_err("answers", "must be an object of question key to value")]
    errors: list[Error] = []
    known = set(question_keys(defn))
    for k in answers:
        if k not in known:
            errors.append(_err(f"answers.{k}", "unknown question"))
    given = {k: v for k, v in answers.items() if k in known and not _is_empty(v)}
    shown = visible_questions(defn, given)
    shown_keys = {q["key"] for q in shown}
    for k in given:
        if k not in shown_keys:
            errors.append(_err(f"answers.{k}", "question is hidden by its condition and must not be answered"))
    for q in shown:
        k = q["key"]
        if k not in given:
            if q.get("required"):
                errors.append(_err(f"answers.{k}", "required"))
            continue
        if p := _answer_problem(q, given[k]):
            errors.append(_err(f"answers.{k}", p))
    return errors


# ---- version lifecycle ------------------------------------------------------

_TRANSITIONS: dict[str, dict[VersionStatus, VersionStatus]] = {
    "submit": {VersionStatus.DRAFT: VersionStatus.PENDING_APPROVAL},
    "approve": {VersionStatus.DRAFT: VersionStatus.APPROVED,
                VersionStatus.PENDING_APPROVAL: VersionStatus.APPROVED},
    "reject": {VersionStatus.PENDING_APPROVAL: VersionStatus.DRAFT},
}


def transition(action: str, current: VersionStatus) -> VersionStatus | None:
    """Next status for a lifecycle action, or None if not allowed from `current`."""
    return _TRANSITIONS[action].get(VersionStatus(current))


def editable(status: VersionStatus, frozen: bool) -> bool:
    """Only drafts that no survey has used can be edited."""
    return VersionStatus(status) == VersionStatus.DRAFT and not frozen
