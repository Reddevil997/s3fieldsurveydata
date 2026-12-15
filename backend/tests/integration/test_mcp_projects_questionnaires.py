"""Workflow: Claude reads a project and its documents, then drafts a questionnaire for approval."""

import pytest
from fastapi.testclient import TestClient

from tests.integration.mcp_helpers import BASE, call_tool, data_of, text_of, tokens_for

DEFN = {
    "schema": 1, "languages": ["en", "te"],
    "sections": [{"key": "intro", "title": {"en": "About you"}, "questions": [
        {"key": "uses_upi", "type": "single_choice", "text": {"en": "Do you accept UPI?", "te": "UPI?"},
         "required": True, "options": [{"value": "yes", "label": {"en": "Yes"}}, {"value": "no", "label": {"en": "No"}}]},
        {"key": "why_not", "type": "long_text", "text": {"en": "Why not?"}, "required": False,
         "show_if": {"question": "uses_upi", "op": "equals", "value": "no"}},
    ]}],
}


@pytest.fixture
def mcp_client(db):
    from app.main import create_app

    with TestClient(create_app(), base_url=BASE) as c:
        yield c


@pytest.fixture
def project(db, make_user):
    from app.core.config import get_settings
    from app.modules.files.service import FilesService
    from app.modules.identity.domain import Actor, Role
    from app.modules.projects.service import ProjectService

    adm, _ = make_user("admin", username="adm1")
    actor = Actor(adm.id, Role.ADMIN)
    cfg = get_settings()
    p = ProjectService(db, cfg).create_project(actor, {
        "name": "Tea stalls", "brief": "Digital payments at tea stalls", "target_count": 40,
        "respondent_fields": ["area"]})
    f = FilesService(db, cfg).store_bytes(actor, "brief.txt", "text/plain", b"Focus on Kukatpally.")
    db.commit()
    ProjectService(db, cfg).add_document(actor, p["id"], {"title": "Brief", "tags": ["brief"], "file_id": f.id})
    return p


def test_claude_reads_project_and_drafts_questionnaire(mcp_client, project):
    tok = tokens_for(mcp_client, "adm1")["access_token"]
    pid = str(project["id"])

    projects = data_of(call_tool(mcp_client, tok, "list_projects"))
    assert [p["name"] for p in projects["items"]] == ["Tea stalls"]
    assert data_of(call_tool(mcp_client, tok, "get_project_stats", {"project_id": pid}))["target_count"] == 40

    docs = data_of(call_tool(mcp_client, tok, "list_documents", {"project_id": pid, "tag": "brief"}))["items"]
    text = data_of(call_tool(mcp_client, tok, "read_document_text", {"file_id": str(docs[0]["file"]["id"])}))
    assert text["text"] == "Focus on Kukatpally."

    assert "show_if" in text_of(call_tool(mcp_client, tok, "questionnaire_format"))
    bad = data_of(call_tool(mcp_client, tok, "validate_questionnaire", {"definition": {"schema": 2}}))
    assert bad["valid"] is False and bad["errors"]
    assert data_of(call_tool(mcp_client, tok, "validate_questionnaire", {"definition": DEFN}))["valid"] is True

    q = data_of(call_tool(mcp_client, tok, "create_questionnaire_draft",
                          {"project_id": pid, "title": "UPI adoption", "definition": DEFN, "notes": "from brief"}))
    v = q["versions"][0]
    assert v["status"] == "draft" and v["source"] == "claude"

    listed = data_of(call_tool(mcp_client, tok, "list_questionnaires", {"project_id": pid}))["items"]
    assert listed[0]["approved_version"] is None

    edited = data_of(call_tool(mcp_client, tok, "edit_questionnaire_draft",
                               {"version_id": str(v["id"]), "definition": DEFN, "notes": "tweaked"}))
    assert edited["notes"] == "tweaked"
    v2 = data_of(call_tool(mcp_client, tok, "add_questionnaire_version_draft",
                           {"questionnaire_id": str(q["id"]), "definition": DEFN}))
    assert v2["version"] == 2 and v2["status"] == "draft"


def test_invalid_draft_is_rejected_with_reasons(mcp_client, project):
    tok = tokens_for(mcp_client, "adm1")["access_token"]
    res = call_tool(mcp_client, tok, "create_questionnaire_draft",
                    {"project_id": str(project["id"]), "title": "Bad", "definition": {"schema": 1, "sections": []}})
    assert res["isError"] and "validation_failed" in text_of(res)


def test_no_approval_tool_is_exposed(mcp_client, project):
    from tests.integration.mcp_helpers import rpc

    tok = tokens_for(mcp_client, "adm1")["access_token"]
    names = {t["name"] for t in rpc(mcp_client, tok, "tools/list").json()["result"]["tools"]}
    assert not {n for n in names if "approve" in n or "submit" in n or "delete" in n}
