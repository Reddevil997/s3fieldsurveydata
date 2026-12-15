"""Workflow: Claude reads an uploaded project document through the connector."""

import pytest
from fastapi.testclient import TestClient

from tests.integration.mcp_helpers import BASE, call_tool, data_of, text_of, tokens_for


@pytest.fixture
def mcp_client(db):
    from app.main import create_app

    with TestClient(create_app(), base_url=BASE) as c:
        yield c


def test_read_document_text_pages_through_a_text_file(mcp_client, make_user, db):
    from app.core.config import get_settings
    from app.modules.files.service import FilesService
    from app.modules.identity.domain import Actor, Role

    adm, _ = make_user("admin", username="adm1")
    content = "Project brief: tea stall owners in Kukatpally.\n" * 10
    f = FilesService(db, get_settings()).store_bytes(Actor(adm.id, Role.ADMIN), "brief.txt", "text/plain",
                                                     content.encode())
    db.commit()
    tok = tokens_for(mcp_client, "adm1")["access_token"]
    first = data_of(call_tool(mcp_client, tok, "read_document_text", {"file_id": str(f.id), "max_chars": 100}))
    assert first["supported"] and first["text"] == content[:100]
    assert first["next_offset"] == 100 and first["file"]["filename"] == "brief.txt"
    rest = data_of(call_tool(mcp_client, tok, "read_document_text",
                             {"file_id": str(f.id), "offset": 100, "max_chars": 50_000}))
    assert first["text"] + rest["text"] == content and rest["next_offset"] is None


def test_unknown_document_is_a_tool_error(mcp_client, make_user):
    import uuid

    make_user("admin", username="adm2")
    tok = tokens_for(mcp_client, "adm2")["access_token"]
    res = call_tool(mcp_client, tok, "read_document_text", {"file_id": str(uuid.uuid4())})
    assert res["isError"] and "not_found" in text_of(res)
