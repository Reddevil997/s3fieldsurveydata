"""Export rules: the table layout (one row per survey, one column per question key) and the
CSV/XLSX encodings, including spreadsheet formula-injection protection.

Pure Python. No FastAPI or SQLAlchemy imports (enforced by tests/unit/test_layering.py).
"""

import csv
import io
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

FORMATS = {"csv": "text/csv", "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}
FIXED_COLUMNS = ["survey_id", "respondent_code", "surveyor_username", "surveyor_name", "started_at",
                 "submitted_at", "language", "questionnaire_version", "lat", "lng", "accuracy_m", "flags"]
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
MAX_EXPORT_DAYS = 366


def question_columns(definitions: list[dict]) -> list[str]:
    """Question keys across all questionnaire versions used, in definition order, without repeats."""
    keys: dict[str, None] = {}
    for defn in definitions:
        for sec in defn.get("sections", []):
            for q in sec.get("questions", []):
                keys.setdefault(q["key"], None)
    return list(keys)


def cell(value: Any) -> Any:
    """Flatten an answer for a spreadsheet cell: lists joined with '; ', dicts as key=value."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        return "; ".join(str(cell(v)) for v in value)
    if isinstance(value, dict):
        return "; ".join(f"{k}={cell(v)}" for k, v in value.items())
    return value


def safe_text(value: Any) -> Any:
    """Neutralise text that a spreadsheet would run as a formula (CSV/formula injection)."""
    if isinstance(value, str) and value.startswith(FORMULA_PREFIXES):
        return "'" + value
    return value


def local_time(at: datetime | None, tz: str) -> str:
    return at.astimezone(ZoneInfo(tz)).strftime("%Y-%m-%d %H:%M:%S") if at else ""


def build_table(surveys: list[dict], definitions: list[dict], respondent_fields: list[str],
                tz: str) -> tuple[list[str], list[list[Any]]]:
    """Header and rows. Each survey dict has the FIXED_COLUMNS data plus `profile` and `answers`."""
    questions = question_columns(definitions)
    profile_cols = [f"respondent.{f}" for f in respondent_fields]
    header = FIXED_COLUMNS + profile_cols + questions
    rows = []
    for s in surveys:
        row = [
            str(s["survey_id"]), s["respondent_code"], s["surveyor_username"], s["surveyor_name"],
            local_time(s["started_at"], tz), local_time(s["submitted_at"], tz), s["language"],
            s["questionnaire_version"], s.get("lat") if s.get("lat") is not None else "",
            s.get("lng") if s.get("lng") is not None else "",
            s.get("accuracy_m") if s.get("accuracy_m") is not None else "", "; ".join(s.get("flags") or []),
        ]
        row += [cell((s.get("profile") or {}).get(f)) for f in respondent_fields]
        row += [cell((s.get("answers") or {}).get(k)) for k in questions]
        rows.append([safe_text(v) for v in row])
    return header, rows


def to_csv(header: list[str], rows: list[list[Any]]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    w.writerows(rows)
    return ("﻿" + buf.getvalue()).encode("utf-8")  # BOM so Excel shows Telugu/Hindi correctly


def to_xlsx(header: list[str], rows: list[list[Any]], title: str) -> bytes:
    from openpyxl import Workbook

    wb = Workbook(write_only=True)
    ws = wb.create_sheet(title=(title or "Surveys")[:31])
    ws.append(header)
    for r in rows:
        ws.append(r)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def range_problem(date_from: date | None, date_to: date | None) -> str | None:
    if date_from and date_to:
        if date_from > date_to:
            return "from must be on or before to"
        if (date_to - date_from).days + 1 > MAX_EXPORT_DAYS:
            return f"range may cover at most {MAX_EXPORT_DAYS} days"
    return None


def filename(project_name: str, fmt: str, now: datetime) -> str:
    slug = "".join(c if c.isalnum() else "-" for c in project_name.lower()).strip("-")[:60] or "project"
    return f"{slug}-surveys-{now.strftime('%Y%m%d-%H%M%S')}.{fmt}"
