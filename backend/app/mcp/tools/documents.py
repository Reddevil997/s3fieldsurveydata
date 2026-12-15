"""Project documents (briefs, tagged reference material) as text."""

import uuid
from typing import Annotated

from mcp.server.mcpserver import MCPServer
from pydantic import Field

from app.mcp.context import run_as_caller
from app.mcp.documents.service import DocumentTextService

READ_ONLY = {"readOnlyHint": True, "openWorldHint": False}


def register(server: MCPServer) -> None:
    @server.tool(annotations=READ_ONLY)
    def read_document_text(
        file_id: Annotated[uuid.UUID, Field(description="file.id of a project document")],
        offset: Annotated[int, Field(ge=0, description="Character offset; use next_offset to continue")] = 0,
        max_chars: Annotated[int, Field(ge=1, le=50_000)] = 20_000,
    ) -> dict:
        """Read a document's text (txt, md, csv, docx; PDFs best effort). Long files are paged."""
        return run_as_caller(
            lambda s, cfg, actor: DocumentTextService(s, cfg).read_text(actor, file_id, offset, max_chars))
