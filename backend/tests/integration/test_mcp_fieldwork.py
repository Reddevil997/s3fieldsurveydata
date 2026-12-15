"""Workflow: Claude reviews collected surveys, the dashboard and where surveyors worked."""

import uuid

import pytest
from fastapi.testclient import TestClient

from tests.conftest import auth
from tests.integration.fieldwork_fixtures import now_iso, setup_field, survey_body
from tests.integration.mcp_helpers import BASE, call_tool, data_of, tokens_for


@pytest.fixture
def mcp_client(db):
    from app.main import create_app

    with TestClient(create_app(), base_url=BASE) as c:
        yield c


def test_claude_reviews_fieldwork(mcp_client, db, make_user):
    f = setup_field(db, make_user)
    sv = auth(f["sv_tok"])
    mcp_client.post("/v1/locations/batch", headers=sv, json={"points": [
        {"client_id": str(uuid.uuid4()), "recorded_at": now_iso(-6), "lat": 17.4370, "lng": 78.4480, "source": "periodic"},
        {"client_id": str(uuid.uuid4()), "recorded_at": now_iso(-3), "lat": 17.4376, "lng": 78.4483, "source": "periodic"}]})
    sid = mcp_client.post("/v1/surveys", headers=sv, json=survey_body(f)).json()["id"]

    tok = tokens_for(mcp_client, f["admin"].username)["access_token"]
    listed = data_of(call_tool(mcp_client, tok, "list_surveys", {"project_id": str(f["project"].id)}))
    assert [s["id"] for s in listed["items"]] == [sid]
    survey = data_of(call_tool(mcp_client, tok, "get_survey", {"survey_id": sid}))
    assert survey["answers"]["uses_product"] == "yes" and survey["respondent_profile"]["area"] == "Ameerpet"

    dash = data_of(call_tool(mcp_client, tok, "get_dashboard"))
    assert dash["surveys_total"] == 1

    live = data_of(call_tool(mcp_client, tok, "get_live_positions"))
    assert live["items"][0]["surveyor"]["id"] == str(f["sv"].id)

    summary = data_of(call_tool(mcp_client, tok, "get_location_coverage_summary",
                                {"project_id": str(f["project"].id)}))
    assert summary["totals"]["surveys"] == 1
    day = summary["days"][0]
    assert day["trail_points"] >= 2 and day["distance_km"] > 0

    hist = data_of(call_tool(mcp_client, tok, "get_location_history",
                             {"surveyor_id": str(f["sv"].id), "day": day["day"]}))
    assert len(hist["points"]) == day["trail_points"] and hist["surveys"][0]["id"] == sid


def test_claude_reads_insights_and_saves_impression(mcp_client, db, make_user):
    f = setup_field(db, make_user)
    sv = auth(f["sv_tok"])
    sid = mcp_client.post("/v1/surveys", headers=sv, json=survey_body(f)).json()["id"]
    r = mcp_client.post(f"/v1/surveys/{sid}/insights", headers=sv, json={
        "client_id": str(uuid.uuid4()), "kind": "note", "text": "Owner wants credit, not UPI.", "attachments": []})
    assert r.status_code in (200, 201), r.text

    tok = tokens_for(mcp_client, f["admin"].username)["access_token"]
    insights = data_of(call_tool(mcp_client, tok, "get_field_insights", {"survey_id": sid}))["items"]
    assert insights[0]["text"] == "Owner wants credit, not UPI."
    assert data_of(call_tool(mcp_client, tok, "list_recordings", {"survey_id": sid}))["items"] == []

    imp = data_of(call_tool(mcp_client, tok, "save_impression", {
        "project_id": str(f["project"].id), "survey_id": sid, "scope": "survey",
        "summary": "Interested in short-term credit; UPI already common.",
        "structured": {"interest": "high", "needs": ["credit"]}}))
    assert imp["via"] == "mcp" and imp["reviewed_at"] is None
    listed = data_of(call_tool(mcp_client, tok, "list_impressions", {"project_id": str(f["project"].id)}))
    assert [i["id"] for i in listed["items"]] == [imp["id"]]

    bad = call_tool(mcp_client, tok, "save_impression", {"project_id": str(f["project"].id), "scope": "survey",
                                                         "summary": "no survey id"})
    assert bad["isError"]
